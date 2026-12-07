/** Everything external this project uses or builds on, shown on the home page. Licences as published by each
 *  project; see THIRD_PARTY.md for redistributed data. */
export type Credit = { name: string; detail: string; href: string };

export const CREDITS: { group: string; items: Credit[] }[] = [
  {
    group: "Datasets",
    items: [
      { name: "HotpotQA", detail: "Yang et al., EMNLP 2018. Dev set, distractor setting. CC BY-SA 4.0", href: "https://hotpotqa.github.io" },
      { name: "2WikiMultiHopQA", detail: "Ho et al., COLING 2020. Dev set. Apache 2.0", href: "https://github.com/Alab-NII/2wikimultihop" },
      { name: "MuSiQue", detail: "Trivedi et al., TACL 2022. MuSiQue-Ans dev set. CC BY 4.0", href: "https://github.com/StonyBrookNLP/musique" },
      { name: "Natural Questions", detail: "Kwiatkowski et al., TACL 2019. Dev questions. CC BY-SA 3.0", href: "https://ai.google.com/research/NaturalQuestions" },
      { name: "DPR passages", detail: "Karpukhin et al., EMNLP 2020. Wikipedia passages for NQ, via Tevatron", href: "https://github.com/facebookresearch/DPR" },
      { name: "Wikipedia", detail: "Source text of every study paragraph. CC BY-SA", href: "https://en.wikipedia.org" },
    ],
  },
  {
    group: "Models",
    items: [
      { name: "Qwen2.5-7B-Instruct, Qwen2.5-1.5B-Instruct", detail: "Qwen team, Alibaba. Apache 2.0", href: "https://huggingface.co/Qwen" },
      { name: "Granite-3.3-8B-Instruct, Granite-3.3-2B-Instruct", detail: "IBM. Apache 2.0", href: "https://huggingface.co/ibm-granite" },
      { name: "Phi-3.5-mini-instruct", detail: "Microsoft. MIT", href: "https://huggingface.co/microsoft/Phi-3.5-mini-instruct" },
      { name: "SmolLM2-1.7B-Instruct", detail: "Hugging Face. Apache 2.0", href: "https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct" },
      { name: "Falcon3-1B-Instruct", detail: "Technology Innovation Institute. TII Falcon License 2.0", href: "https://huggingface.co/tiiuae/Falcon3-1B-Instruct" },
      { name: "Mistral-7B-Instruct-v0.3", detail: "Mistral AI. Apache 2.0. Fallback; used only if needed", href: "https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3" },
    ],
  },
  {
    group: "Methods",
    items: [
      { name: "pass^k", detail: "τ-bench, Yao et al., 2024", href: "https://arxiv.org/abs/2406.12045" },
      { name: "ReAct", detail: "Yao et al., ICLR 2023. The agent loop", href: "https://arxiv.org/abs/2210.03629" },
      { name: "Spotlighting", detail: "Hines et al., 2024. The spotlight agent", href: "https://arxiv.org/abs/2403.14720" },
      { name: "AgentDojo", detail: "Debenedetti et al., 2024. Injection through tool output", href: "https://arxiv.org/abs/2406.13352" },
      { name: "Agent reliability metrics", detail: "Consistency, robustness, predictability", href: "https://arxiv.org/abs/2602.16666" },
      { name: "Evidence timing", detail: "Pre, late and absent counter-evidence", href: "https://arxiv.org/abs/2610.11514" },
      { name: "Exact match and F1", detail: "SQuAD, Rajpurkar et al., EMNLP 2016. Answer normalisation", href: "https://arxiv.org/abs/1606.05250" },
      { name: "4-bit NF4 quantisation", detail: "QLoRA, Dettmers et al., NeurIPS 2023", href: "https://arxiv.org/abs/2305.14314" },
      { name: "Statistics", detail: "Wilson (1927) intervals; McNemar (1947) paired test; Cohen (1960) kappa", href: "https://en.wikipedia.org/wiki/McNemar%27s_test" },
    ],
  },
  {
    group: "Software",
    items: [
      { name: "PyTorch, Transformers, bitsandbytes", detail: "Local model inference. BSD-3, Apache 2.0, MIT", href: "https://huggingface.co/docs/transformers" },
      { name: "Hugging Face Hub", detail: "Model and dataset downloads, pinned by revision", href: "https://huggingface.co" },
      { name: "FastAPI, Pydantic, SQLModel, httpx, Typer", detail: "Harness, tool server, storage, CLI. MIT and BSD", href: "https://fastapi.tiangolo.com" },
      { name: "pytest, uv, PyArrow", detail: "Tests, environments, reading dataset files. MIT and Apache 2.0", href: "https://docs.astral.sh/uv/" },
      { name: "React, Vite, TypeScript", detail: "This dashboard. MIT and Apache 2.0", href: "https://react.dev" },
      { name: "Inter, JetBrains Mono, Space Grotesk", detail: "Fonts via Fontsource. SIL Open Font License 1.1", href: "https://fontsource.org" },
    ],
  },
  {
    group: "Services and tools",
    items: [
      { name: "Vercel", detail: "Hosts this site", href: "https://vercel.com" },
      { name: "GitHub", detail: "Source code", href: "https://github.com/riju-talk/faultline" },
      { name: "Google Stitch", detail: "Early visual design of the dashboard", href: "https://stitch.withgoogle.com" },
      { name: "Claude Code (Anthropic)", detail: "AI assistance in writing code and documents", href: "https://claude.com/claude-code" },
      { name: "Bifrost, Groq, Tavily", detail: "Optional integrations, not used in the study", href: "https://github.com/maximhq/bifrost" },
    ],
  },
];
