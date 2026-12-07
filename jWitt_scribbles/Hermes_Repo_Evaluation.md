# PCA Lab — repository evaluation and criticism

Evaluated: 2026-12-06 by Hermes agent (Nous Research)
Location: `C:\repos\PCA_Lab`
Branch at inspection: `parallel_runs_refactor`
Snapshot: 30 commits on `main`, 225 tracked files, 2 real contributors (Joe ~180 commits, Joseph Webb 18), history Nov 26 → Dec 2, 2026.

**Scale:** 5,923 lines of Python in `src/sre_pca` (18 modules), 3,924 lines in 22 test files, 4,398 lines of Markdown across 44 `.md` + 32 `.html` docs, ~2,700 lines of demo-service code (9 services + `app/main.py` 649 lines), 487 lines of k6 load profiles, 6 modules / 15 lessons.

**Live checks run during the inspection:** `pytest -q` → 149 passed, 3 deselected, 25.6s (offline). `ruff check .` → clean. `ruff format --check .` → 37 of 118 files unformatted.

---

## What is genuinely good

- **`core.py` is careful statistics, not a demo.** Explicit standardization with a σ floor (`rel_std_floor * |mu|`, `abs_std_floor`) so near-constant metrics don't explode; SPE/Q reconstruction error; `k` chosen by variance target but clamped to `n-1` "or recon error is always 0"; baseline selection rules recorded in the output as `baseline_rule`; `to_dict`/`from_dict` plus `fingerprint()` for frozen-vs-refit comparison. That is a real MLOps spine, not a notebook.
- **Ground truth is actually used.** `core.evaluate()` computes per-fault detection fraction and a held-out-normal false-flag rate; `chapter_report()` gives `seconds_to_first_flag`. `benchmark.py` compares PCA against plain per-metric bounds on chronological training / held-out-healthy / fault windows — teaching "try the simple rule first," which most PCA anomaly tutorials skip.
- **Caveats are documented where they belong.** `docs/modules/01-one-service/en-US/pca-method.md:96` explains the `rate()[1m]` smearing and why the evaluator excludes the next four samples; `lesson-1-single-faults.md:148` documents the baseline fallback to the first 40% of the window; `pca-method.md:98` names data leakage in the deseasoning path and calls those runs retrospective.
- **Docs are treated as tested code.** `tests/test_documentation.py` (647 lines, 24 tests) enforces link resolution, lesson-template consistency across all modules, Markdown/HTML ownership, shell↔PowerShell command pairing, and that report-schema docs match the CLI. Lesson write-ups quote real numbers ("kept 5 components, 93.7%, threshold 2.14", "flagged 53 of 60 `busy` samples, named `app_rss_mb` on 44").
- Clean type-annotation discipline (~100% return annotations, 88–100% parameter annotations), ruff config, `uv.lock` committed, `pyproject.toml` with `[dependency-groups]`.

---

## Criticism, ranked

### 1. CI never tests the code

`.github/workflows/` has two workflows. `documentation-checks.yml` is path-filtered to `README.md`, `docs/**`, `notebooks/**` and runs only 4 test files (`test_documentation`, `test_lesson_localization`, `test_prediction_exercises`, `test_notebook`). `live-documentation-checks.yml` is `workflow_dispatch` only. A PR touching only `src/sre_pca/core.py` triggers **zero** automated checks — `test_core.py`, `test_runs.py`, `test_dataset_builder.py` never run in CI.

**Fix:** add a `pytest -q` + `ruff check` job with no path filter.

### 2. No LICENSE

Nothing matching `licen*` is tracked. For an educational repo aimed at other SREs, everything else (README, AGENTS.md, glossary) is publishable but legally all-rights-reserved.

### 3. Detector quality is measured but never bounded or aggregated

Across the 26 `summary.json` files on disk: injected-fault detection is 0.95–1.00 (median 1.00), while held-out-normal false-flag rate has a **median of 0.617 — 17 of 22 runs exceed 50%**, best case 0.017 (`module5-learner-pca`), worst 1.00 (`module5-live-pca`).

| run | rows | held-out normal samples | false-flag rate |
|---|---|---|---|
| long-run | 735 | 235 | 0.511 |
| module5-learner-pca / validation | 540 | 176 | 0.017 |
| module3-batch | 417 | 312 | 0.804 |
| module3-batch-model | 417 | 285 | 0.709 |
| module2-long (and `-app`) | 393 | 103 | 0.524 |
| module3-day / `-deseason` | 293 | 232 | 0.677 / 0.728 |
| module4-chaos / `-user` | 252 / 274 | 144 / 157 | 0.104 / 0.115 |
| module4-hops / `-user` | 211 / 231 | 150 / 171 | 0.587 / 0.632 |
| module4-morning-job / `-user` | 193 | 125 / 131 | 0.712 / 0.817 |
| module2-short (and `-app`) | 161 | 46 | 0.870 |
| short-run | 100 | 22 | 0.227 |
| module5-live-pca-baseline | 110 | 26 | 0.962 |
| module5-live-pca | 37 | 1 | 1.000 |

Some of that is the lesson's point (Module 3 *is* "is a healthy level incident-like?") and the docs admit it (`lesson-1-single-faults.md:184`), but nothing states an acceptable false-positive budget, and no test asserts a band: `tests/test_short_run.py:137-141` only checks `0 <= flagged_frac <= 1`. A refactor that moved the false-positive rate from 2% to 80% would pass CI. Given the in-flight "parallel runs" refactor, this is the highest-value missing guard.

**Fix:** a `reports/**/summary.json` aggregator plus a documented false-positive budget per module and a test asserting recorded evidence stays inside it.

### 4. Threshold calibration is in-sample

`fit_pca` sets `threshold = quantile(baseline errors, 0.99)` — for the recorded Module 0 evidence that is a 0.99 quantile of **22 training rows**, effectively the maximum in-sample error; `module5-live-pca` analysed 37 total rows. No held-out calibration path, no analytic SPE limit (Jackson–Mudholkar / Box *t*), no warning when `n_baseline` is small.

`--var-target 0.90` is equally arbitrary and shows it: same window, deseasoned → `k` 5→2, threshold 2.14→2.38; `module2-short` 3.13 vs `module2-short-app` 2.48. Nothing picks `k` from held-out data.

### 5. Two god-modules and an undocumented one

`scenario.py` 1,479 lines (`run_scenario` 180 lines, `main` 147), `cli.main` 231 lines, and `dataset_builder.py` 1,206 lines with **0% docstring coverage** over 38 functions — and it duplicates compose orchestration (`stack_up`/`stack_down`, `begin_load`, `run_command`, `central_prometheus_config`) that also lives in `scenario.py` / `runs.py`.

**Fix:** extract shared docker/compose orchestration into one module.

### 6. Two hand-maintained shell implementations

`scripts/lab.sh` (7.4 KB) and `scripts/lab.ps1` (9.2 KB) expose the same 21 subcommands today; the only pairing test checks that the *docs* pair commands, not that the scripts behave the same. Drift is a matter of time.

**Fix:** both thin-wrap a single Python entrypoint.

### 7. Repo weight and clutter

- `.git` is 17 MB after 7 days, driven by committed notebook outputs (`module4_chaos_run.ipynb` 2.77 MB, `module5_explorer.ipynb` 765 KB).
- `jWitt_scribbles/` publishes 17 working notes including a 113 KB `grok-design-doc-612f29c6.md`.
- 17 branches, **14 not merged into `main`** (squash-merge leftovers), plus a second remote `lysacor` with a different naming scheme.
- Commit messages on `main` include `some stuff`, `Docu improve a thon`, `initial commit from grok stuff`.
- **33 files are uncommitted** (+189 / −69) since Dec 2 while HEAD sits on `parallel_runs_refactor` — four days of work with no commit.

### 8. Smaller gaps

- `.gitignore` has **no `.env` entry** (only `.env.example`), so the first `.env` created from it is untracked-but-committable.
- `requirements.txt` uses `>=` floors while `app/requirements.txt` is fully pinned and `uv.lock` is canonical — three dependency stories.
- No mypy / `py.typed` / coverage config / pre-commit / CODEOWNERS / CHANGELOG, despite annotations good enough for mypy.
- `README.md`'s module table stops at Module 4 while `docs/README.md` and `docs/modules/05-boundaries/` ship Module 5.
- `plots.py`, `prom.py`, `synthetic.py` have no direct tests.

---

## Priority order

1. Add `LICENSE`.
2. Add an unfiltered `pytest + ruff` CI job.
3. Commit or stash the 33-file working tree; prune the 14 stale branches.
4. Write a `reports/**/summary.json` aggregator that prints detection and false-positive rate per run, publish a false-positive budget per module, and add a test asserting recorded evidence stays inside it.
5. Add an out-of-sample threshold option (`--threshold-chapters`) and a small-`n_baseline` warning.
6. Split the shared orchestration out of `scenario.py` / `dataset_builder.py`.
7. Strip notebook outputs (`nbstripout`) and move `jWitt_scribbles/` out of the shipped tree.
8. `.env` in `.gitignore`, Module 5 in the README table, mypy + format check in CI.

**Bottom line:** the intellectual core is sound and better documented than most production anomaly-detection code; the weak points are all around it — CI that does not exercise it, no license, and detector performance that is measured but never held to a standard.
