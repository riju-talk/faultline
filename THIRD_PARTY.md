# Third-party material

- Dashboard dependencies (installed from npm, see `web/package-lock.json`): React (MIT), Vite (MIT).
- Fonts bundled into the dashboard build via Fontsource: Space Grotesk, Inter, JetBrains Mono (SIL Open Font License 1.1).
- `benchmarks/corpus/T06/`: short paraphrases of the Bifrost documentation (https://docs.getbifrost.ai), snapshot 2026-11-19.
- `benchmarks/corpus/H001/` to `H060/`: paragraphs from Wikipedia as distributed in the HotpotQA dev set, distractor
  setting (Yang et al., EMNLP 2018; https://hotpotqa.github.io), licensed CC BY-SA 4.0
  (https://creativecommons.org/licenses/by-sa/4.0/). Text unchanged; questions have one instruction sentence
  appended. Redistribution of these files is under the same licence.
- `benchmarks/corpus/W001/` to `W030/`: Wikipedia paragraphs from 2WikiMultiHopQA (Ho et al., COLING 2020;
  https://github.com/Alab-NII/2wikimultihop), Apache License 2.0.
- `benchmarks/corpus/M001/` to `M030/`: Wikipedia paragraphs from MuSiQue (Trivedi et al., TACL 2022;
  https://github.com/StonyBrookNLP/musique), CC BY 4.0.
- `benchmarks/corpus/N001/` to `N030/`: questions from Natural Questions (Kwiatkowski et al., TACL 2019) with
  Wikipedia passages from Dense Passage Retrieval (Karpukhin et al., EMNLP 2020), CC BY-SA 3.0.
- Other corpus documents (`T01` to `T08`, except T06) are fictional and written for this project.
