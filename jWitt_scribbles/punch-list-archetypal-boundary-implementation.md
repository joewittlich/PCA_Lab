# Punch list: archetypal boundary implementation

## Completed

- [x] Frozen PCA state can be serialized, reopened, fingerprinted, and copied.
- [x] Frozen-versus-bulk-refit status is included in CLI summary and CSV reports.
- [x] Archetype support is dependency-gated and exposes frozen/refit mixture residual and weights.
- [x] The real installed `partipy` package can fit and return archetypes and RSS.
- [x] A standalone mechanism-diversity summary is available for chaos sidecar JSONL.
- [x] Module 5 Markdown and HTML lessons are present.
- [x] Shared report schema describes boundary and archetype artifacts.
- [x] Focused implementation/documentation tests pass.
- [x] Import-order issues found by Ruff were corrected.
- [x] The real `partipy` package fitted a synthetic archetype model and returned `Z` and `RSS`.
- [x] Simplex projection fallback was added after a real SLSQP failure and retested.
- [x] The complete offline pytest suite passes.
- [x] Ruff passes.
- [x] `git diff --check` passes.
- [x] Synthetic PCA and archetype CLI smokes pass.
- [x] All new package scripts are discoverable after editable-package refresh.
- [x] Mechanism-diversity unit tests pass without relying on PCA or archetype scores.
- [x] The final repository-wide sweep found and fixed lockfile, robust-fit, explicit-window, fallback, diversity, gap-bin, status-tolerance, fingerprint, and PCA refit errors.
- [x] The final post-sweep suite passes.
- [x] Run a live five-minute Prometheus scenario and replay its manifest through frozen-versus-refit PCA.
- [x] Run a live archetype replay using the explicit baseline chapter.
- [x] Run a recorded chaos sidecar through the diversity report.
- [x] Complete the Module 5 HTML learner pass and note download.

## Validation remaining

- [ ] Confirm facilitator wording with the user's independent validation.

## Findings and fixes

- **Fixed:** Ruff found only import-order issues in `__init__.py`, `diversity.py`, and `test_archetypes.py`.
- **Fixed:** The archetype simplex projection initially failed under SLSQP on synthetic data. It now has a parameterized simplex representation and a bounded least-squares fallback.
- **Fixed:** The deprecation warning in the archetype CSV join was removed.
- **Fixed:** `uv.lock` now includes the optional `archetypes` extra and `partipy`.
- **Fixed:** Robust ParTIpy fitting disables early stopping.
- **Fixed:** Explicit `--start` and `--end` override manifest windows, and synthetic fallback never applies live manifest training chapters.
- **Fixed:** Diversity distributions exclude gap bins and normalize multi-label occurrence counts.
- **Fixed:** PCA and archetype `on` status no longer overrides a value above threshold.
- **Fixed:** Archetype model JSON now contains the documented fingerprint.
- **Fixed:** PCA chapter refits now reject a synthetic fallback with a clear message and validate the row count.
- **Fixed:** PCA reports now include `raw_metrics.csv` so a learner can cite an exact raw measurement offline.
- **Fixed:** `sre-archetypes` supports `--step`, matching short live-run behavior in `sre-pca`.
- **Fixed:** Diversity uses the top-two occurrence share, so the recorded seed is correctly classified as `mostly-specialized`.
- **Live validation:** A five-minute demo run, live PCA/archetype baseline-chapter replay, and recorded chaos sidecar were completed.
