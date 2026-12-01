# ragcal

Calibrated retrieval-augmented generation over high-energy-physics literature: a
question-answering system that abstains when it is likely to be wrong, with a
statistical guarantee on the error rate of the questions it does answer.

> **Status: Phase 0 (scaffold). There are no results yet.**
> This README becomes results-first (ablation table with confidence intervals,
> risk-coverage plot) in Phase 6.
> The plan is in [PLAN.md](PLAN.md); progress, decisions and open questions are in
> [STATUS.md](STATUS.md).

## Quickstart

Requirements: [uv](https://docs.astral.sh/uv/) and Docker. uv installs Python 3.12
itself.

```bash
uv sync                              # create .venv with the locked dependencies
uv run pytest                        # run the tests
uv run pre-commit install            # optional: run the checks on every commit
docker compose up --detach --wait    # start Qdrant and wait until it is healthy
```

Qdrant then listens on `http://localhost:6333` (dashboard at `/dashboard`).
`docker compose down` stops it and keeps the data; add `--volumes` to delete the data.

## Configuration

Two kinds of configuration are kept apart:

| | Experiment config | Machine settings |
|---|---|---|
| Holds | everything that determines a result | where things are on this machine |
| Source | one YAML file per experiment | `RAGCAL_*` environment variables or `.env` (see [.env.example](.env.example)) |
| In the config hash | yes | no |

Experiment configs are validated strictly: an unknown key, a duplicated key or a
wrong type stops the run. `ragcal.provenance` computes the two identifiers every
result will carry from Phase 2 on: the git SHA (marked `-dirty` if there were
uncommitted changes) and the hash of the resolved config.

## Continuous integration

Continuous integration (CI) means that every time code is pushed, a fresh machine
checks the repository out and runs the project's checks. The important word is
*fresh*: that machine has none of your laptop's state. There is no leftover virtual
environment, no file you forgot to commit, no environment variable set months ago.
"Green in CI" therefore means "works from what is in git, and from nothing else",
which is the same standard as reproducing an analysis from its published inputs.

On GitHub, CI is configured by YAML files in `.github/workflows/`. This project has
one, [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

### Vocabulary

| Term | Meaning | In this project |
|---|---|---|
| Workflow | One YAML file: what to run, and when | `ci.yml` |
| Event | What starts a workflow | a push to `main`, a push to a branch with an open pull request, or the manual *Run workflow* button |
| Job | A list of steps that run on one machine. Jobs run in parallel and share nothing | `lint`, `typecheck`, `test`, `services` |
| Runner | The virtual machine a job runs on. Created for the job, destroyed after it | `ubuntu-24.04`, hosted by GitHub |
| Step | One shell command, or one action | `uv run pytest` |
| Action | A reusable step that someone else published | `actions/checkout` clones the repository, `astral-sh/setup-uv` installs uv |

### What runs

| Job | Command | It fails when |
|---|---|---|
| Lint | `uv run ruff check .`<br>`uv run ruff format --check .` | the code has a likely bug that is visible without running it (unused import, undefined name), or is not formatted the way the formatter would format it |
| Type-check | `uv run mypy` | the type annotations contradict each other, for example a function is called with the wrong kind of argument |
| Tests | `uv run pytest` | a test fails, or emits a warning |
| Services | `docker compose up --detach --wait`, then a request to Qdrant | the services in `compose.yaml` do not start or do not become healthy |

The first three jobs begin with the same preparation: clone the repository, install
uv, then `uv sync --locked` to install Python and the dependencies.

### Why it is set up this way

- **Parallel jobs, not a chain.** The four jobs are independent, so one push reports
  every problem at once: a formatting error does not hide a failing test. The cost is
  that each job installs the environment for itself (about 15 seconds each, measured).
  To make a job wait for another one, add `needs: <job>` to it. The smoke evaluation
  planned for Phase 2 will do that, because evaluating code whose tests fail is
  pointless.
- **`uv sync --locked`.** `pyproject.toml` gives version *ranges*; `uv.lock` records
  the exact versions and file hashes those ranges resolved to. `--locked` installs
  exactly what the lock file says and fails if the lock file no longer matches
  `pyproject.toml`. CI and your laptop therefore run identical dependency versions,
  and a new release of some library cannot break the build between two commits.
- **Pinned tools.** The uv version, the runner image and the actions are pinned too.
  `setup-uv` is pinned to a commit hash, because a version tag on someone else's
  repository can be moved to different code later and a commit hash cannot.
- **`permissions: contents: read`.** Each run gets a temporary GitHub token. This
  limits it to reading the repository, so a compromised dependency cannot push code.
- **`concurrency`.** If you push again while a run is in progress, the old run is
  cancelled. Only the result for the latest commit matters.
- **Cache.** `enable-cache: true` keeps uv's download cache between runs, keyed on
  `uv.lock`, so the packages are downloaded once and not on every run.

### When a job fails

On a pull request each job appears as a check with a green tick or a red cross.
*Details* opens the log; the failing step is expanded. Every job is a plain command,
so you can reproduce a failure locally with the same versions:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

`uv run ruff check --fix .` and `uv run ruff format .` repair most lint and formatting
failures. The pre-commit hooks run ruff and mypy at commit time, which catches most
of these before they reach CI.

If a check passes locally but fails in CI, the cause is nearly always state that
exists only on your machine. The usual suspects: a file that was never committed
(`git status`), a lock file that was not updated after editing `pyproject.toml`
(`uv lock`), or an environment variable.

To make green CI a requirement and not just a signal, GitHub can block merging into
`main` until the checks pass: *Settings → Branches → Add branch protection rule →
Require status checks to pass*.
