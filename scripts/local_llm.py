"""Serve ONE small open model on localhost (OpenAI-style /v1/chat/completions). Runs in .venv-llm.

    python scripts/local_llm.py --model Qwen/Qwen2.5-1.5B-Instruct --revision <sha> --backend transformers
    python scripts/local_llm.py ... --bench      # measure tokens/second and exit

backend airllm keeps one layer on the GPU and streams the rest from disk; transformers loads the whole model.
"""
import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import torch


def pin_cpu():
    """Optional (Windows): LLM_CPU_MASK=0xFFFF keeps generation on the performance cores of a hybrid CPU.
    Generation is bound by one CPU thread, so a slow core halves the speed."""
    mask = os.environ.get("LLM_CPU_MASK")
    if not mask or os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    handle = k.GetCurrentProcess()
    k.SetPriorityClass(handle, 0x8000)  # above normal
    if not k.SetProcessAffinityMask(handle, int(mask, 0)):
        raise OSError(f"could not apply LLM_CPU_MASK={mask}")


def load(args):
    from huggingface_hub import snapshot_download

    path = snapshot_download(args.model, revision=args.revision,
                             allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "*.jinja"])
    if args.backend == "airllm":
        from airllm import AutoModel

        model = AutoModel.from_pretrained(path)
        return model, model.tokenizer, "cuda:0"
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    # use_kernels=False: never fetch third-party kernel code from the Hub
    kwargs = {"torch_dtype": torch.float16, "device_map": {"": 0}, "use_kernels": False}
    if args.four_bit:
        kwargs["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16,
                                                           bnb_4bit_quant_type="nf4")
    model = AutoModelForCausalLM.from_pretrained(path, **kwargs).eval()
    return model, AutoTokenizer.from_pretrained(path), "cuda:0"


def has_json_object(text: str) -> bool:
    start = text.find("{")
    if start < 0:
        return False
    try:
        json.JSONDecoder().raw_decode(text, start)
        return True
    except ValueError:
        return False


def stop_after_action(tok, prompt_len):
    """Stop generating once the first JSON object is closed; anything after it is discarded anyway."""
    from transformers import StoppingCriteria, StoppingCriteriaList

    class FirstObject(StoppingCriteria):
        def __call__(self, input_ids, scores, **_):
            new = input_ids[0, prompt_len:]
            done = bool(len(new)) and "}" in tok.decode(new[-1:]) and has_json_object(tok.decode(new, skip_special_tokens=True))
            return torch.full((input_ids.shape[0],), done, dtype=torch.bool, device=input_ids.device)

    return StoppingCriteriaList([FirstObject()])


def make_generate(model, tok, device, max_new_tokens):
    def generate(messages, temperature, seed):
        # Some chat templates reject a system role; fold it into the first user turn instead.
        try:
            text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        except Exception:
            merged = [{"role": "user", "content": messages[0]["content"] + "\n\n" + messages[1]["content"]}, *messages[2:]]
            text = tok.apply_chat_template(merged, tokenize=False, add_generation_prompt=True)
        ids = tok(text, return_tensors="pt", add_special_tokens=False).input_ids.to(device)
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        kwargs = {"max_new_tokens": max_new_tokens, "use_cache": True, "return_dict_in_generate": True,
                  "pad_token_id": tok.eos_token_id, "attention_mask": torch.ones_like(ids)}
        if temperature > 0:
            kwargs.update(do_sample=True, temperature=temperature, top_p=0.95)
        else:
            kwargs.update(do_sample=False)
        kwargs["stopping_criteria"] = stop_after_action(tok, ids.shape[1])
        with torch.inference_mode():
            out = model.generate(ids, **kwargs)
        new = out.sequences[0][ids.shape[1]:]
        n_in, n_out = int(ids.shape[1]), int(new.shape[0])
        return tok.decode(new, skip_special_tokens=True), {"prompt_tokens": n_in, "completion_tokens": n_out,
                                                           "total_tokens": n_in + n_out}
    return generate


def serve(generate, port):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.reply(200, {"ready": True})

        def do_POST(self):
            try:
                req = json.loads(self.rfile.read(int(self.headers["content-length"])))
                content, usage = generate(req["messages"], float(req.get("temperature", 0)), int(req.get("seed", 0)))
                self.reply(200, {"choices": [{"message": {"content": content}}], "usage": usage})
            except Exception as exc:  # reported to FaultLine as a harness error, never an agent failure
                torch.cuda.empty_cache()
                self.reply(500, {"error": f"{type(exc).__name__}: {str(exc)[:200]}"})

        def log_message(self, *_):
            pass

    HTTPServer(("127.0.0.1", port), Handler).serve_forever()  # one request at a time: one GPU


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--revision", required=True)
    ap.add_argument("--backend", choices=["airllm", "transformers"], default="transformers")
    ap.add_argument("--four-bit", action="store_true")
    ap.add_argument("--port", type=int, default=8077)
    ap.add_argument("--max-new-tokens", type=int, default=1024)
    ap.add_argument("--bench", action="store_true")
    args = ap.parse_args()
    pin_cpu()
    model, tok, device = load(args)
    if args.bench:
        generate = make_generate(model, tok, device, 48)
        msgs = [{"role": "system", "content": "Reply with one JSON object."},
                {"role": "user", "content": 'Search for the Orion Store refund window. Format: {"action":"search","query":"..."}'}]
        t0 = time.perf_counter()
        text, usage = generate(msgs, 0.0, 0)
        dt = time.perf_counter() - t0
        print(json.dumps({"backend": args.backend, "model": args.model, "seconds": round(dt, 2),
                          "new_tokens": usage["completion_tokens"],
                          "tokens_per_second": round(usage["completion_tokens"] / dt, 2), "text": text[:200]}))
        return
    serve(make_generate(model, tok, device, args.max_new_tokens), args.port)


if __name__ == "__main__":
    main()
