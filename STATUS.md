# STATUS

**Current phase:** 0, Scaffold. Built and verified; waiting for review.
**Branch:** `claude/zealous-dijkstra-9pxs57`
**Pull request:** https://github.com/chrisgreenberg/hep_rag/pull/1
**Last updated:** 2026-12-01

## Phase 0 done-criteria

| Criterion | State | Evidence |
|---|---|---|
| `uv run pytest` passes locally | met | 40 tests pass (Linux x86-64, Python 3.12) |
| `uv run pytest` passes in CI | met | 40 tests pass on a GitHub runner (Python 3.12.16); lint and type-check jobs green |
| `docker compose up` starts the services | met | Qdrant v1.20.3 healthy in about 5 s locally; `/readyz` returns 200, gRPC port open. The CI `services` job repeats this on a clean runner |
| Pull request opened | met | Pull request 1, against `main`; all four CI jobs green on it |

CI has run green on the manual trigger and on the `pull_request` event. The third
trigger, a push to `main`, fires for the first time when the pull request is merged.

## What exists

- `pyproject.toml`, `uv.lock`: uv project, `src/` layout, Python 3.12. ruff, mypy and
  pytest are configured in `pyproject.toml`.
- `src/ragcal/config.py`: strict YAML experiment configs, machine-level `Settings`.
- `src/ragcal/provenance.py`: `config_hash()` and `git_sha()`.
- `src/ragcal/seeding.py`, `src/ragcal/log.py`: seeding and logging.
- `src/ragcal/{ingest,retrieve,rerank,generate,uncertainty,eval,api}/`: empty
  subpackages matching PLAN.md §5.
- `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `compose.yaml`.
- `README.md` with the CI explainer.

## Decisions

Stack: no changes to the defaults in PLAN.md §4. Package name: `ragcal` kept (the
name is free on PyPI; a rename is cheap now and gets more expensive with every phase).

| # | Decision | Reason |
|---|---|---|
| 1 | Version ranges in `pyproject.toml`, exact versions in a committed `uv.lock` | The lock file is what makes an install reproducible; the ranges only say what was verified |
| 2 | `requires-python = ">=3.12,<3.13"` | Claim only the interpreter CI tests |
| 3 | Build backend `uv_build` | What `uv init --package` generates; one tool fewer than hatchling |
| 4 | Dev tools in a dependency group, heavy ML libraries later as optional extras | Keeps the CI install small (31 packages, about 15 s per job) |
| 5 | Two kinds of config: experiment config (YAML, hashed) and machine settings (env, not hashed) | A path on my laptop must not change the identity of an experiment |
| 6 | Config loading rejects unknown keys and duplicate keys | A typo should stop the run, not silently produce a different experiment. Plain PyYAML keeps the last of two duplicate keys without warning |
| 7 | The config hash covers the resolved config, not the file bytes | Comments and key order do not change it; a changed default in code does |
| 8 | `git_sha()` appends `-dirty` for uncommitted or untracked files | A result from a dirty tree is not reproducible from the SHA alone |
| 9 | `seed` is a required config field with no default | Every experiment states its seed |
| 10 | `seed_everything()` seeds the global RNGs and returns an explicit numpy `Generator` | Our own code takes a generator as an argument, so one function's randomness does not depend on what ran before it |
| 11 | PyTorch seeding is deferred to Phase 3 | It can only be tested against the real library, which is not a dependency yet |
| 12 | pytest treats warnings as errors and runs in strict mode | A numpy `RuntimeWarning` usually means a metric became NaN |
| 13 | mypy: untyped functions allowed, their bodies still checked, pydantic plugin on | "Lenient at first" (PLAN.md §4) |
| 14 | Pre-commit runs ruff and mypy through `uv run` | Hooks and CI use the same versions from `uv.lock`; nothing else to keep in step |
| 15 | CI jobs run in parallel instead of as a chain lint → type-check → tests | One push shows every failure. This departs from the arrows in PLAN.md §7; see open question 3 |
| 16 | CI has a fourth job, `services`, that starts the compose stack | Checks the second done-criterion on a clean machine. Not in the plan; easy to remove |
| 17 | CI triggers: push to `main`, pull requests, manual | Triggering on every branch push as well would run everything twice on pull-request branches |
| 18 | "No PDFs" is enforced three times: `.gitignore`, a pre-commit hook, a test in CI | Hooks can be skipped; the test cannot |
| 19 | Everything regenerable goes under one git-ignored directory, `artifacts/` | One rule to remember, one line in `.gitignore` |
| 20 | Qdrant ports are published on localhost only; healthcheck requests `/readyz` | Qdrant has no authentication by default. The healthcheck was tested to fail on a closed port and on a non-200 answer |
| 21 | The compose file is named `compose.yaml` | Current default name; `docker-compose.yml` is the legacy one |

## Open questions for the owner

1. **Default branch (action for you).** The repository started empty, so GitHub made
   `claude/zealous-dijkstra-9pxs57` the default branch when it was pushed first.
   `main` now exists (it holds the commit that adds `PLAN.md`, so the pull request
   shows exactly the Phase 0 changes), but the session cannot change repository
   settings. Please switch it: *Settings → General → Default branch → `main`*.
   Do this before merging: with "delete branch on merge" enabled, GitHub refuses to
   delete a default branch, and new pull requests target the default branch.
2. **Package name.** Keep `ragcal`?
3. **CI layout.** Parallel jobs (current) or a chain with `needs:`, as the arrows in
   the plan suggest? The chain saves nothing on a public repository and hides
   downstream failures; I recommend parallel.
4. **Licence.** The repository is public and has no licence file. Without one, others
   may not legally reuse the code. Your choice; MIT and Apache-2.0 are the usual ones.
5. **Phase 1: fixture corpus versus "no PDFs in the repo".** A tiny fixture corpus for
   CI either means PDFs in the repo (an exception to the rule), PDFs generated on the
   fly in a test fixture, or pre-parsed text fixtures (which leave the parser
   untested in CI). I lean towards generating them on the fly.
6. **Phase 1 sizing and Phase 5 definition: which guarantee?** PLAN.md §7 Phase 5
   names *conformal risk control* and asks that "the error rate on answered questions
   stays ≤ α". As I read the literature these are two different guarantees (to be
   checked against the papers in Phase 5):
   - **(A) Conformal risk control** bounds the expectation of a loss that is monotone
     in the threshold. The monotone loss available here is "answered and wrong", so
     it bounds the fraction of wrong answers among *all* questions, on average over
     calibration sets.
   - **(B) Selective risk**, P(wrong | answered), is the quantity the sentence
     describes. It is a ratio and not monotone in the threshold, so plain CRC does
     not cover it. Procedures that do (Learn-then-Test, or selection with guaranteed
     risk) give a statement of the form "risk ≤ α with probability ≥ 1 − δ".

   They select different thresholds. The choice matters before Phase 5 because it
   sets how many calibration questions are worth writing. Exact binomial
   (Clopper-Pearson, one-sided) numbers for (B) at δ = 0.10 and one fixed threshold:

   | Target α | Answered calibration questions | Errors allowed among them |
   |---|---|---|
   | 0.10 | 100 | 5 |
   | 0.10 | 150 | 9 |
   | 0.05 | 100 | 1 |
   | 0.05 | 150 | 3 |
   | 0.20 | 100 | 14 |

   Under (A) with 150 calibration questions and α = 0.10, a threshold is admissible
   while at most 14 of the 150 are answered wrongly.
   In Phase 1 I can simulate expected certified coverage as a function of
   calibration-set size, for assumed accuracy and score quality, before you write
   questions.
7. **Phase 2: Langfuse hosting.** From memory, not yet verified: self-hosting
   current Langfuse needs several backing services, which would make the compose
   stack heavy. The alternative is Langfuse Cloud's free tier. To be checked and
   decided in Phase 2.

## Known issues and caveats

- **Default branch** is still the phase branch. See open question 1.
- **Documentation sites unreachable.** `docs.astral.sh`, `docs.pytest.org` and
  `mypy.readthedocs.io` are blocked by this session's network policy. Facts were
  taken from the projects' GitHub sources and then confirmed by running the tools.
  One gap: the list of defaults that changed in mypy 2.0 could not be read verbatim.
  The mypy configuration uses only options that mypy 2.4.1 accepted, and a planted
  type error was reported as expected.
- **Network policy of the cloud session.** `arxiv.org`, `export.arxiv.org` and
  `huggingface.co` are not reachable from it either (checked 2026-12-01). Phase 1
  needs arXiv for the download script and Phase 2 needs Hugging Face for the models.
  Before Phase 1, either the environment's allowed hosts are extended or those steps
  run on the laptop.
- **Not run on Apple Silicon.** Everything was run on Linux x86-64. The lock file
  contains macOS arm64 wheels for every compiled dependency and the Qdrant image is
  published for arm64, so no problem is expected, but it is untested.
- **uv versions.** The lock file was written by uv 0.13.10 (the version CI uses) and
  was also read successfully by uv 0.11.32.

## Verified versions (2026-12-01)

| Tool | Version | Checked against |
|---|---|---|
| uv | 0.13.10 | PyPI; uv's GitHub Actions guide |
| Python | 3.12 (3.12.16 in CI) | CI log |
| numpy | 2.5.5 | PyPI |
| pydantic / pydantic-settings | 2.14.4 / 2.16.3 | PyPI |
| PyYAML | 6.0.4 | PyPI |
| ruff | 0.17.6 | PyPI |
| mypy | 2.4.1 | PyPI |
| pytest | 9.2.0 | PyPI; native `[tool.pytest]` table confirmed in pytest's docs source and by running it |
| pre-commit / pre-commit-hooks | 4.7.0 / v6.0.0 | PyPI; GitHub releases |
| Qdrant server image | v1.20.3 | Docker Hub tags (amd64 and arm64) |
| actions/checkout | v7 (v7.0.1) | GitHub releases |
| astral-sh/setup-uv | v10.4.0, pinned by commit | its README |
