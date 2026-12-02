# Final evaluation: archetypal boundary implementation

## Scope delivered

The work adds a frozen-versus-refit geometry path without changing the existing PCA or chaos lessons.

### Frozen PCA

- PCA coefficients can be serialized, reopened, copied, and fingerprinted.
- `--compare-refit` compares a frozen historical fit with a separate bulk-refit fit.
- Reports include frozen/refit fingerprints, thresholds, `k`, reconstruction residual, top contributor, status, and status-change counts.
- Model JSON and CSV fields preserve UTC timestamps and existing analysis output.

### Archetypal analysis

- `partipy` is optional and dependency-gated.
- `ArchetypeModel` stores columns, scales, means, archetypes, threshold, and fingerprint.
- `sre-archetypes` fits frozen and optional refit boundaries.
- Projection reports mixture weights, residual, top archetype, and boundary status.
- The real installed `partipy==0.2.0` package was exercised and returned archetypes and RSS.
- A simplex projection fallback was added after synthetic SLSQP failures.

### Mechanism diversity

- `sre-chaos-diversity` summarizes chaos sidecar mechanisms without PCA or archetype scores.
- The report separates mechanism counts, caller impact, co-occurrence, coverage, and specialized-versus-mixed status.
- Mechanism tags reuse the existing chaos judge.

### Module 5 documentation

- Module 5 has Markdown and HTML indexes.
- Two lessons cover frozen versus refit and optional archetypes versus sidecar diversity.
- The root documentation and Module 4 navigation link to Module 5.
- The shared report schema documents boundary and diversity artifacts.

## Verification

### Automated

- Full suite after learner/live validation fixes: **127 passed, 3 live-only deselected**
- Ruff: **passed**
- `git diff --check`: **passed**
- Pylance syntax checks: **passed** for changed Python files
- Focused core, report, archetype, diversity, and documentation tests: **passed**

### Command smoke

- Verified `sre-pca --help`
- Verified `sre-archetypes --help`
- Verified `sre-chaos-diversity --help`
- Synthetic frozen-versus-refit PCA smoke: **passed**
- Synthetic frozen-versus-refit archetype smoke: **passed**
- Real `partipy` fit in the selected workspace environment: **passed**
- Editable package refresh: **passed**
- `uv lock --check`: **passed**
- Five-minute live scenario: **passed**
- Live PCA and archetype baseline-chapter replays: **passed**
- Recorded chaos diversity replay: **passed**
- Browser learner navigation, note entry, and download: **passed**

### Final repository sweep

The final independent review found eight contract or edge-case issues. All were fixed and retested:

- The lockfile now includes the `archetypes` extra and `partipy`.
- Robust PartTI fitting disables early stopping.
- Explicit time bounds override a manifest query window.
- Synthetic fallback ignores manifest training chapters and bounds.
- Diversity calculations normalize multi-label occurrences and exclude sidecar gap bins.
- `outside` status cannot be overwritten by the tolerance band.
- Archetype model JSON contains the documented fingerprint.
- PCA chapter refits reject synthetic fallback and too-short selections cleanly.

### Live and recorded replay

Completed against the running stack and saved evidence:

- A five-minute live scenario produced run `20261202T205521Z`.
- PCA replay used the explicit `baseline` chapter, 36 training rows, and 5-second samples.
- Archetype replay used the same baseline and sample rate.
- Recorded chaos run `20261201T162023Z` produced a 240-valid-bin diversity report with one gap.
- The HTML learner path was completed through note saving.

See [Module 5 learner validation](module5-learner-validation.md) for commands and exact evidence.

## Strengths

- The implementation keeps the existing PCA workflow backward compatible.
- Frozen coefficients are reproducible and have stable fingerprints.
- Frozen and refit operations are separate models; one-sample projection does not mutate coefficients.
- Archetypal support remains optional.
- The chaos sidecar diversity report does not reuse the PCA result as causal evidence.
- Report and documentation contracts are tested together.

## Remaining risks

- Archetype projection uses a fallback least-squares simplex solution when SLSQP does not converge. It returns normalized weights but should be compared against the real package fit on replay data.
- The archetype threshold is learned from historical mixture residual. It is not a caller-impact threshold.
- Bulk refit semantics vary by selected chapter. A report must always show `refit_rule` and `refit_chapters`.
- The mechanism-diversity thresholds and classifications are intentionally descriptive, not clinical incident severity.
- Facilitator wording for `mostly-specialized` and the learner pacing still await the user's independent review.

## Punch list

The agent-side implementation and live learner validation are complete. Remaining work is limited to the user's independent facilitator review:

1. Repeat the live or recorded commands on the user's preferred run.
2. Confirm the `mostly-specialized` interpretation for seed `4cc03a9e4fbedd4b`.
3. Confirm Module 5 HTML pacing and optional-help placement.
4. Incorporate that feedback in a follow-up documentation-only commit if needed.
