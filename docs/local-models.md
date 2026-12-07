# Local small models

Real model runs without an API key: one small open model at a time on the local GPU.

## Setup (once)

```
uv venv .venv-llm --python 3.12
uv pip install --python .venv-llm/Scripts/python.exe torch --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv-llm/Scripts/python.exe airllm transformers accelerate safetensors bitsandbytes
uv pip uninstall --python .venv-llm/Scripts/python.exe kernels
```

Remove `kernels`: with it installed, Transformers can fetch third-party kernel code from Hugging Face and run it.

**Status:** the pipeline has not yet produced a completed experiment. No local-model results are published.

The server also loads Transformers models with `use_kernels=False`.

## Speed measured 2026-12-04

Qwen2.5-1.5B-Instruct, one 14-token reply, RTX 5050 Laptop 8 GB, single cold generation per engine:

| Engine | Seconds | Tokens/s |
|---|---|---|
| AirLLM | 145.8 | 0.1 |
| Transformers (fp16) | 7.4 | 1.9 (includes first-call warm-up) |

At AirLLM's rate a run needing several hundred output tokens takes over an hour, so it cannot cover the grid.

## Run

```
uv run python scripts/run_local_models.py bench                      # speed per backend
# `run` defaults to Transformers with 2 agents at once (--backend, --parallel), one model server per agent
uv run python scripts/run_local_models.py fetch --models qwen7b       # download first; resumes after a dropped connection
uv run python scripts/run_local_models.py run --label pilot --seeds 1
uv run python scripts/run_local_models.py run --label main --seeds 5
uv run python scripts/run_local_models.py clean                      # delete all cached weights
```

Rerunning the same `--label` resumes the stored experiment and retries harness errors.
Weights live in `data/hf-cache` and are kept; `--delete-weights` removes a model's folder after a complete run, `clean` removes all.

## Models (one per family, ungated)

| Key | Hugging Face id | Revision | Weights | Precision |
|---|---|---|---|---|
| qwen | Qwen/Qwen2.5-1.5B-Instruct | 989aa7980e4c | 3.09 GB | fp16 |
| smollm | HuggingFaceTB/SmolLM2-1.7B-Instruct | 31b70e2e869a | 3.42 GB | fp16 |
| granite | ibm-granite/granite-3.3-2b-instruct | 707f574c6205 | 5.07 GB | fp16 |
| falcon | tiiuae/Falcon3-1B-Instruct | 28ba2251970a | 3.34 GB | fp16 |
| phi | microsoft/Phi-3.5-mini-instruct | 2fe192450127 | 7.64 GB | 4-bit NF4 |
| qwen7b | Qwen/Qwen2.5-7B-Instruct | a09a35458c70 | 15.2 GB | 4-bit NF4 |
| granite8b | ibm-granite/granite-3.3-8b-instruct | 51dd4bc2ade4 | 16.3 GB | 4-bit NF4 |
| mistral7b | mistralai/Mistral-7B-Instruct-v0.3 | c170c708c41d | 14.5 GB | 4-bit NF4 (fallback, used only if needed) |

Sizes and revisions read from the Hugging Face API on 2026-12-04. Each model keeps its own license.
Phi is quantized because fp16 does not fit in 8 GB, so its numbers are not a like-for-like precision comparison.

## What is recorded

Model id, full revision, backend, quantization, temperature, `max_new_tokens`, and a seed per call
(`run seed × 1000 + call number`). Seeds make sampling repeatable on the same machine and library versions; GPU
kernels are not guaranteed to be bit-identical.
