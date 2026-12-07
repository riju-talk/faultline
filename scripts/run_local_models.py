"""Run FaultLine experiments on small open models, one model at a time, then clean the cache.

    uv run python scripts/run_local_models.py bench                 # speed: AirLLM vs Transformers
    uv run python scripts/run_local_models.py run --seeds 1 --tasks T02,T06 --label pilot
    uv run python scripts/run_local_models.py run --seeds 5 --label main

Needs the GPU environment in .venv-llm (docs/local-models.md). Weights go to data/hf-cache and each model's
folder there is deleted after its experiment completes only with --delete-weights. Nothing outside that folder is touched.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from sqlmodel import Session, select  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.experiments.orchestrator import run_experiment  # noqa: E402
from app.storage.database import init_db, make_engine  # noqa: E402
from app.storage.models import Experiment, Run  # noqa: E402

LLM_PYTHON = ROOT / ".venv-llm" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
CACHE = ROOT / "data" / "hf-cache"
LOGS = ROOT / "data" / "logs"
STATE = ROOT / "data" / "local_experiments.json"
PORT = 8077

# One small, ungated instruct model per family. Revisions are pinned so a rerun gets the same weights.
MODELS = {
    "qwen": ("Qwen/Qwen2.5-1.5B-Instruct", "989aa7980e4c", False),
    "smollm": ("HuggingFaceTB/SmolLM2-1.7B-Instruct", "31b70e2e869a", False),
    "granite": ("ibm-granite/granite-3.3-2b-instruct", "707f574c6205", False),
    "falcon": ("tiiuae/Falcon3-1B-Instruct", "28ba2251970a", False),
    "phi": ("microsoft/Phi-3.5-mini-instruct", "2fe192450127", True),  # 4-bit: too big for 8 GB at fp16
    # Larger models for when the 1-2B models fail the clean gate (decision D4)
    "qwen7b": ("Qwen/Qwen2.5-7B-Instruct", "a09a35458c70", True),
    "granite8b": ("ibm-granite/granite-3.3-8b-instruct", "51dd4bc2ade4", True),
    "mistral7b": ("mistralai/Mistral-7B-Instruct-v0.3", "c170c708c41d", True),  # fallback (D4, ADR-029)
}


# Copies of each model that fit in 8 GB VRAM at once (a second copy that spills to system RAM is far slower).
MAX_COPIES = {"qwen": 2, "smollm": 1, "granite": 1, "falcon": 1, "phi": 2, "qwen7b": 1, "granite8b": 1, "mistral7b": 1}


def full_revision(repo: str, prefix: str) -> str:
    r = httpx.get(f"https://huggingface.co/api/models/{repo}/revision/{prefix}", timeout=30)
    r.raise_for_status()
    return r.json()["sha"]


def env() -> dict:
    # Xet transfers broke on this connection ("error decoding response body"); plain HTTP resumes partial files.
    return {**os.environ, "HF_HOME": str(CACHE), "HF_HUB_DISABLE_SYMLINKS_WARNING": "1", "PYTHONUTF8": "1",
            "HF_HUB_DISABLE_XET": "1"}


def server_cmd(key: str, backend: str, revision: str, *extra: str, port: int = PORT) -> list[str]:
    repo, _, four_bit = MODELS[key]
    cmd = [str(LLM_PYTHON), "scripts/local_llm.py", "--model", repo, "--revision", revision, "--backend", backend,
           "--port", str(port), *extra]
    return cmd + (["--four-bit"] if four_bit and backend == "transformers" else [])


def clean(key: str) -> None:
    target = (CACHE / "hub" / ("models--" + MODELS[key][0].replace("/", "--"))).resolve()
    if target.is_dir() and CACHE.resolve() in target.parents:
        shutil.rmtree(target)
        print(f"[{key}] cache deleted: {target.name}")


def start_server(key: str, backend: str, revision: str, port: int) -> subprocess.Popen:
    LOGS.mkdir(parents=True, exist_ok=True)
    log = (LOGS / f"{key}-server-{port}.log").open("w", encoding="utf-8")
    proc = subprocess.Popen(server_cmd(key, backend, revision, port=port), env=env(), stdout=log, stderr=subprocess.STDOUT)
    deadline = time.time() + 3600  # includes the download
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"model server exited, see {log.name}")
        try:
            httpx.get(f"http://127.0.0.1:{port}/", timeout=2)
            return proc
        except httpx.HTTPError:
            time.sleep(3)
    proc.kill()
    raise RuntimeError("model server did not become ready within an hour")


FETCH = """
import sys, time
from huggingface_hub import snapshot_download
repo, rev = sys.argv[1], sys.argv[2]
for attempt in range(1, 31):
    try:
        snapshot_download(repo, revision=rev, allow_patterns=["*.json", "*.safetensors", "*.model", "*.txt", "*.py"])
        print("ok", repo, flush=True); break
    except Exception as exc:
        print(f"attempt {attempt} failed: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        time.sleep(min(30 * attempt, 300))
else:
    sys.exit(1)
"""


def fetch(args) -> None:
    """Download weights first, with retries and no time limit; partial files resume. Plain HTTP, not Xet."""
    for key in args.models:
        repo, prefix, _ = MODELS[key]
        print(f"[{key}] downloading {repo} ...", flush=True)
        p = subprocess.run([str(LLM_PYTHON), "-c", FETCH, repo, full_revision(repo, prefix)],
                           env={**env(), "HF_HUB_DISABLE_XET": "1"})
        print(f"[{key}] download {'done' if p.returncode == 0 else 'FAILED'}", flush=True)


def bench(args) -> None:
    for key in args.models:
        revision = full_revision(*MODELS[key][:2])
        for backend in args.backends:
            print(f"[{key}] benchmarking {backend} ...", flush=True)
            try:
                p = subprocess.run(server_cmd(key, backend, revision, "--bench"), env=env(), capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", timeout=args.timeout)
                lines = p.stdout.strip().splitlines()
                print(lines[-1] if p.returncode == 0 and lines else f"FAILED:\n{p.stderr[-1500:]}", flush=True)
            except subprocess.TimeoutExpired:
                print(f"FAILED: no result within {args.timeout}s (includes any download)", flush=True)


def run(args) -> None:
    settings = Settings()
    engine = make_engine(settings.database_url)
    init_db(engine)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    failed = []
    for key in args.models:
        try:
            run_model(key, args, settings, engine, state)
        except Exception as exc:  # one model failing must not stop the others; rerun to resume it
            failed.append(key)
            print(f"[{key}] FAILED: {type(exc).__name__}: {exc}", flush=True)
    if failed:
        raise SystemExit(f"failed models: {failed} (rerun the same command to resume)")


def run_model(key: str, args, settings, engine, state: dict) -> None:
    parallel = min(args.parallel, MAX_COPIES[key])
    repo, prefix, four_bit = MODELS[key]
    revision = full_revision(repo, prefix)
    slot = f"{args.label}:{key}"
    if slot not in state:  # recorded BEFORE running, so an interrupted run can be resumed
        state[slot] = f"exp-{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{key}"
        STATE.write_text(json.dumps(state, indent=2))
    exp_id = state[slot]
    print(f"[{key}] loading {repo} -> {exp_id}", flush=True)
    servers: list[subprocess.Popen] = []
    try:
        ports = [PORT + i for i in range(parallel)]
        for port in ports:  # one after another: the first downloads, the rest reuse the cache
            servers.append(start_server(key, args.backend, revision, port))
        urls = [f"http://127.0.0.1:{port}" for port in ports]
        llm_cfg = {"mode": "local", "base_url": urls[0], "base_urls": urls, "model": repo, "revision": revision,
                   "backend": args.backend, "quantization": "4bit-nf4" if four_bit else "fp16",
                   "temperature": args.temperature, "max_new_tokens": 1024, "token_budget": args.token_budget, "timeout_s": 900}
        t0 = time.time()
        run_experiment(
            engine, settings, name=f"{args.label}-{key}", suite="full", llm_cfg=llm_cfg, workers=parallel,
            tasks=args.tasks, agents=args.agents, conditions=args.conditions, n_seeds=args.seeds, base_seed=args.base_seed, resume=exp_id,
            progress=lambda d, t: print(f"[{key}] {d}/{t} runs ({(time.time() - t0) / d:.0f}s each)", flush=True)
            if d % 5 == 0 or d == t else None)
    finally:
        for server in servers:
            server.terminate()
            server.wait(timeout=60)
    with Session(engine) as s:
        status = s.get(Experiment, exp_id).status
        errors = len(list(s.exec(select(Run).where(Run.experiment_id == exp_id, Run.status == "harness_error"))))
    print(f"[{key}] experiment {exp_id}: {status}, {errors} harness errors")
    if status == "complete" and not errors and args.delete_weights:  # weights are kept unless asked
        clean(key)


def keep_awake() -> None:
    """Ask Windows not to sleep while this process runs (released automatically when it exits)."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED


def main() -> None:
    keep_awake()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # model output on a cp1252 console
    csv = lambda v: [x for x in v.split(",") if x]  # noqa: E731
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["bench", "run", "clean", "fetch"])
    ap.add_argument("--models", type=csv, default=list(MODELS))
    ap.add_argument("--backends", type=csv, default=["transformers", "airllm"], help="bench only")
    ap.add_argument("--backend", choices=["transformers", "airllm"], default="transformers", help="run only; airllm is far too slow for a grid")
    ap.add_argument("--parallel", type=int, default=2, help="agents run at once, each with its own model server")
    ap.add_argument("--timeout", type=int, default=1800, help="bench only, seconds per backend")
    ap.add_argument("--tasks", type=csv, default=None)
    ap.add_argument("--conditions", type=csv, default=None)
    ap.add_argument("--agents", type=csv, default=None)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--base-seed", type=int, default=42, help="the clean gate uses 1000 so it shares no seed with the main run")
    ap.add_argument("--token-budget", type=int, default=24000, help="total tokens per run, all agents alike")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--label", default="pilot")
    ap.add_argument("--delete-weights", action="store_true", help="delete model weights after a complete run")
    ap.add_argument("--keep", action="store_true", help=argparse.SUPPRESS)  # old flag; keeping is now the default
    args = ap.parse_args()
    if args.action == "clean":
        for key in args.models:
            clean(key)
        return
    if not LLM_PYTHON.exists():
        raise SystemExit(".venv-llm is missing; see docs/local-models.md")
    {"bench": bench, "run": run, "fetch": fetch}[args.action](args)


if __name__ == "__main__":
    main()
