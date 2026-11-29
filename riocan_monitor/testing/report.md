# Relevance test results

147 labelled real records (86 news, 20 development_application, 12 building_permit, 14 council_agenda, 15 by_law); labels: {2: 13, 1: 33, 0: 100, 3: 1}. Alert = score 2 or 3.

| Method | Records | Exact | Within 1 | MAE | Relevant vs not | Alert precision | Alert recall | Alert F1 |
|---|---|---|---|---|---|---|---|---|
| A: Ask the LLM (one call, no definition) | 147 | 40% | 90% | 0.71 | 49% | 30% | 64% | 0.41 |
| B: One informed call (definition + facts + RAG, no gate) | 147 | 71% | 100% | 0.29 | 77% | 88% | 50% | 0.64 |
| C: Agentic workflow v1 (Nov 25) - hybrid search, k=4 | 118 | 59% | 98% | 0.44 | 67% | 62% | 36% | 0.46 |
| C_keyword_k4: Agentic workflow v1 - keyword search only, k=4 | 118 | 65% | 99% | 0.36 | 72% | 86% | 43% | 0.57 |
| C_hybrid_k8: Agentic workflow v1 - hybrid search, k=8 | 118 | 62% | 99% | 0.40 | 69% | 86% | 43% | 0.57 |
| C2: Agentic workflow v2 (code-first gate, AIF property names, RioCan's examples) - hybrid search, k=4 | 147 | 68% | 99% | 0.33 | 74% | 67% | 71% | 0.69 |
| C2_keyword_k4: Agentic workflow v2 - keyword search only, k=4 | 147 | 65% | 99% | 0.35 | 71% | 67% | 57% | 0.61 |
| System: Dashboard as built: workflow C2 for news and planning records, code rules for permits, code filter before agenda items | 147 | 69% | 99% | 0.32 | 75% | 65% | 79% | 0.71 |

**Permits: code rules vs LLM workflow** (12 permits): exact 50% vs 42%, mean error 0.50 vs 0.58.

**Code filter before the model (council agendas and by-laws)**: 8 of 29 records sent to the model (72% of calls saved); 8 of 8 labelled-relevant records kept; alerts dropped: 0.
