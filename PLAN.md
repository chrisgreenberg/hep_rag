# PLAN.md — Calibrated RAG over HEP literature

> Handoff spec for a Claude Code session. Read this whole file before writing code.
> Work phase by phase. **Stop at the end of each phase** for review before starting the next.

---

## 1. Project thesis

A retrieval-augmented generation (RAG) system over high-energy-physics papers that **knows when it doesn't know** and backs that up with statistical guarantees.

The point is *not* another "PDF → vector DB → chatbot" demo. The repo should show three things:

1. **Measurement first.** Every component gets evaluated, and every reported number has a bootstrap confidence interval.
2. **Real modelling work.** A cross-encoder reranker fine-tuned in PyTorch, plus visual late-interaction retrieval.
3. **Guaranteed abstention.** Conformal risk control caps the error rate on the questions the system chooses to answer.

The headline outputs are a results table of ablations with error bars and a risk-coverage plot.

## 2. Owner context (how to work with me)

- I'm an experimental physicist (PhD, CMS/CERN) working in applied AI. I'm strong in Python, LangGraph/LangChain, FastAPI, Langfuse/LangSmith and evaluation.
- **I'm new to PyTorch training loops and CI/CD.** I want to learn both hands-on. For those parts:
  - Write explicit, readable code: a plain PyTorch training loop, **not** hidden behind a high-level `Trainer`.
  - Explain the design choices briefly in comments and in the phase summary.
- Communication: be direct and concise. Flag trade-offs and uncertainties explicitly instead of picking silently.
- Treat statistical rigour as a feature: no claim without error bars, and honest reporting of null results.

## 3. Hard constraints

- **No employer IP.** This is a personal project. Don't reuse code, data or internal names from any employer or client work. Everything is implemented from scratch or built on public open-source libraries.
- **No PDFs in the repo.** Ship download scripts plus a manifest (arXiv IDs, URLs, licences). Generated artefacts (indexes, checkpoints, caches) are git-ignored.
- **Split by paper, never by question.** Papers used for training, calibration and test must be disjoint. Enforce this in code with an assertion, and test it.
- **Reproducibility.** Seed everything, give each experiment its own config file, and log the git SHA and config hash with every result.
- **Pin and verify versions.** Check the current recommended versions and APIs of libraries (parsers, vector store, ColPali engine, etc.) before using them. Don't rely on memory.
- Laptop-friendly by default (Apple Silicon, MPS). Heavy jobs should be configurable so they can be offloaded later.

## 4. Stack (defaults; propose changes if you have a good reason)

| Concern | Default |
|---|---|
| Env / packaging | `uv`, `pyproject.toml`, Python 3.12 |
| Config | pydantic-settings + YAML |
| Quality | ruff, mypy (lenient at first), pytest, pre-commit |
| CI | GitHub Actions: lint, type-check, tests, and a smoke-eval on a tiny fixture corpus |
| Containers | Docker + docker-compose (vector DB, API) |
| PDF parsing | Compare 2–3 parsers (e.g. PyMuPDF, Docling, one other) on a sample; keep tables, equations, captions; also render page images |
| Sparse retrieval | BM25 (e.g. `bm25s`) |
| Dense / hybrid | Open embedding model + vector store with hybrid support (e.g. Qdrant); fusion via RRF |
| Visual retrieval | ColPali-style late interaction on page images |
| Reranker | Cross-encoder, fine-tuned in raw PyTorch |
| Generation | LLM behind a thin provider-agnostic interface (API or local) |
| Tracing | Langfuse |
| Experiment tracking | MLflow (local) |
| Serving | FastAPI |

## 5. Repository layout

```
.
├── PLAN.md                 # this file
├── STATUS.md               # running log: phase, decisions, open questions (keep updated)
├── README.md               # results-first (table + risk-coverage plot), filled in at Phase 6
├── pyproject.toml
├── configs/
│   ├── corpus.yaml
│   ├── chunking/
│   ├── retrieval/
│   ├── rerank/
│   └── experiments/        # one YAML per ablation
├── data/
│   ├── manifest.csv        # arXiv IDs, licence, split assignment
│   ├── download.py
│   └── gold/               # hand-written Q&A set (JSONL) + labelling guide
├── src/ragcal/
│   ├── ingest/             # parsing, chunking, page rendering
│   ├── retrieve/           # bm25, dense, hybrid, late_interaction
│   ├── rerank/             # dataset, model, train loop, inference
│   ├── generate/
│   ├── uncertainty/        # confidence scores, conformal calibration
│   ├── eval/               # retrieval metrics, answer checks, judge, bootstrap
│   └── api/
├── experiments/            # runners + result artefacts (git-ignored outputs)
├── tests/
│   └── fixtures/           # tiny corpus for CI smoke-eval
└── .github/workflows/ci.yml
```

(The package name `ragcal` is a placeholder; rename if a better name comes up.)

## 6. Data

- **Corpus:** 300–500 public HEP papers (arXiv hep-ex / hep-ph), optionally plus CMS public notes. Record licences in the manifest.
- **Split assignment (by paper):** `train` ~60% (only for synthetic training data), `calib` ~20%, `test` ~20%. Store the split in `manifest.csv`.
- **Gold set:** ~300 questions written by me, drawn only from `calib` and `test` papers. Schema per line:
  ```json
  {"qid": "...", "paper_id": "...", "split": "calib|test",
   "type": "factual|numeric_table|figure|multi_hop|unanswerable",
   "question": "...", "answer": "...", "evidence": [{"paper_id": "...", "page": 3, "span": "..."}]}
  ```
  Provide a labelling guide (`data/gold/GUIDE.md`) and a small CLI or notebook to help me write and check entries. **Don't generate gold questions with an LLM.** Suggesting candidates for me to accept or edit is fine.
- **Synthetic training data (reranker):** LLM-generated queries from `train`-split chunks, with hard negatives mined from BM25 and dense results. Keep the generation prompt and parameters versioned.

## 7. Phases

Each phase ends with: green CI, an updated `STATUS.md`, a short summary to me (what was built, decisions, open questions), and **a stop for review**.

### Phase 0 — Scaffold
- uv project, src layout, pydantic config loading, logging, seeding utility.
- ruff, mypy, pytest, pre-commit.
- GitHub Actions workflow: lint → type-check → tests. Add a README section explaining the workflow (CI is new to me).
- Docker Compose with the vector store service.
- **Done when:** `uv run pytest` passes locally and in CI; `docker compose up` starts the services.

### Phase 1 — Ingestion and gold-set tooling
- `data/download.py` + manifest; paper-level split assignment with a test for disjointness.
- Parser comparison on ~20 papers: a short report on table, equation and caption fidelity; pick a default.
- Chunking strategies as config (fixed-size, section-aware, …); page-image rendering for visual retrieval.
- Gold-set schema, validator, labelling guide, authoring helper.
- Tiny fixture corpus + fixture gold set for CI.
- **Done when:** the corpus ingests end-to-end and the gold-set validator runs in CI.

### Phase 2 — Baselines and evaluation harness *(backbone, do this carefully)*
- Retrievers: BM25, dense, hybrid (RRF), all behind one interface.
- Retrieval metrics: recall@k, nDCG@k, MRR, broken down by question type.
- Answer evaluation:
  - Deterministic layer: numeric consistency with the evidence, citation validity (cited chunks exist and contain support).
  - LLM judge with a fixed rubric. **Check the judge against my labels** on a subset and report agreement (Cohen's κ, confusion matrix).
- Bootstrap CIs (resampling questions) for every metric. Paired bootstrap for comparing two systems.
- Langfuse tracing; MLflow logging (config, git SHA, metrics).
- `experiments/run.py --config configs/experiments/<name>.yaml` produces a results row.
- CI runs a smoke-eval on the fixture corpus.
- **Done when:** a baseline results table with CIs is produced from a single command.

### Phase 3 — Fine-tuned reranker (PyTorch, hands-on)
- Dataset: synthetic queries + positives + mined hard negatives from the `train` split only.
- Model: an open cross-encoder checkpoint; **raw PyTorch training loop** (DataLoader, optimizer, LR schedule with warmup, gradient clipping, mixed precision if supported on MPS, early stopping on a held-out validation set of train papers, checkpointing).
- Log loss curves and validation metrics to MLflow.
- Ablation: no reranker vs off-the-shelf vs fine-tuned, on the `test` gold set, with paired-bootstrap significance.
- Watch for a training/test mismatch between synthetic and human questions, and report the gap.
- **Done when:** the ablation table exists and I can follow and rerun the training script.

### Phase 4 — Visual late-interaction retrieval
- ColPali-style retriever over page images (verify the current library and checkpoints first).
- Evaluate on the full set and specifically on the `figure` and `numeric_table` slices; compare to the text retrievers and try fusing them.
- Stretch: LoRA fine-tune on synthetic data from `train` papers.
- **Done when:** a per-slice comparison with CIs is in the results table.

### Phase 5 — Conformal abstention *(headline result)*
- Confidence score candidates: top retrieval score, reranker margin, self-consistency across N sampled answers, judge confidence. Compare their discriminative power (AUROC for answer correctness).
- **Split conformal risk control** on the `calib` split: pick a threshold so that the error rate on answered questions stays ≤ α (with finite-sample correction). The system abstains below the threshold.
- On `test`: empirical risk vs α, coverage (fraction answered), risk-coverage curves for each score.
- Report honestly how loose the guarantee is given the calibration-set size (~150). Include a note on the exchangeability assumption and where it could break (e.g. distribution shift between question types).
- Unanswerable questions should mostly end up in abstention. Report this slice separately.
- **Done when:** the risk-coverage plot and the guarantee-validation table are generated by one command.

### Phase 6 — Service and write-up
- FastAPI `POST /ask` → `{answer | null, abstained, confidence, citations[], trace_id}`; Dockerised.
- README, results first: final results table (with CIs), risk-coverage plot, architecture diagram, how to reproduce, limitations.
- `docs/REPORT.md`: a 3–5 page technical write-up (setup, methods, results, null results, limitations).
- **Done when:** a fresh clone reproduces the headline numbers by following the README.

## 8. Working conventions for the agent

- Keep `STATUS.md` up to date: current phase, decisions made (with a one-line reason), open questions for me, known issues.
- Small, focused commits with descriptive messages. One branch per phase; open a PR at the end of each phase.
- Write tests alongside code, especially for: split disjointness, metric implementations (check against hand-computed values), bootstrap, and conformal threshold selection.
- When an ambiguity would change results (metric definition, split policy, judge rubric), **ask** instead of picking silently.
- Don't optimise anything that isn't measured yet. If a result is a null result, report it as such.

## 9. Start here

1. Read this file.
2. Propose any stack changes and confirm the package name.
3. Execute **Phase 0** only, then stop and summarise.
