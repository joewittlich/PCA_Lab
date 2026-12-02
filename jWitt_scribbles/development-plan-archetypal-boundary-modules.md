# Development plan: archetypal boundary and diversity modules

## 1. Freeze the experimental contract

Create a focused Module 5: **Frozen boundary, new data**.

- Add no archetype fit or chaos changes to the current Module 4 lesson.
- Reuse one recorded or replayable chaos run and one feature set as the first case.
- Train on explicit pre-arm rows only; reject `first_fraction` for this module.
- Separate two operations:
  - **Project:** apply frozen coefficients or polytope vertices to later bins.
  - **Refit:** include later bins and report the resulting changed coefficients or vertices.
- Keep UTC run IDs and sidecar evidence in both operations.

## 2. Extend model and report contracts

Add small, method-neutral boundary interfaces in `src/sre_pca/core.py` or a dedicated companion module.

Required concepts:

- Fit identity and coefficient or boundary hash
- Training rows and training interval
- Freeze versus refit mode
- Boundary status: inside, on, outside, no-score, or coverage-lost
- Residual or reconstruction value
- Contributors or extreme-weight contributors
- One-sample versus bulk-refit indicator

Extend, rather than replace, `summary.json` and `scores.csv`. Add a boundary-comparison report after the existing PCA fields. Serialize PCA means, scales, loadings, `k`, and thresholds so a frozen model can be reopened reproducibly.

## 3. Add frozen-PCA replay

Implement and test the existing PCA as the first frozen-boundary method:

- Load or fit one historical model
- Score later rows without mutating model coefficients
- Refit a separate model with bulk later data
- Report score, coefficient, threshold, and PC-coordinate changes
- Verify model state is unchanged after one-sample projection

Test with synthetic data before live replay:

- Historical baseline projects later normal rows inside it
- One outside point is not added to the fit
- Bulk refit changes at least one coefficient or threshold
- Sparse or dropped columns cannot silently become compliant data

## 4. Add a bounded archetypal-analysis adapter

Make `partipy` or another archetype implementation optional, behind a separate extra and clear import guard.

Add an adapter that exposes:

- Fit archetypes from historical rows
- Project one or many rows
- Return convex-combination weights
- Report residual distance or outside status
- Record archetype count and fit identity
- Distinguish inside, on-boundary, outside, and coverage-lost

Do not make a breach imply a named fault or hop. Keep the existing chaos sidecar as the independent operational explanation check.

## 5. Build the comparison report

Add a CLI command and notebook helpers for frozen, refitted, and archetype views.

A row should carry:

- Local and UTC timestamps
- Run and seed
- Feature set
- Training window and baseline rule
- Fit mode
- Geometric status
- Residual or reconstruction score
- PCA top contributor or archetype weights
- Sidecar mechanism flags
- Caller impact
- Judge result

A bin report must preserve the distinction among:

- True detection
- False positive
- Miss
- Ambiguous
- Flat or under-floor
- Lost impact or quiet
- Collector gap

## 6. Add the diversity view

Use a separate question and report: which mechanisms and extremes occupy a fixed historical or archetypal map.

Metrics should include:

- Distinct active mechanisms
- Number of occupied corners or mixture combinations
- Bin diversity and sparsity
- Mechanism co-occurrence
- Covered fraction of the fixed map
- Missing or underrepresented mechanisms

Keep this derived from sidecar draws and sidecar mechanism activity, not from PCA reconstruction alone.

## 7. Add Markdown and HTML lessons

Add a Module 5 HTML/Markdown pair plus shared references.

The lesson should have:

- Learner question
- Run card
- Explicit historical training window
- First-pass frozen-versus-refit observation
- Optional PartTI/archetypal help
- Second-pass explanation and uncertainty
- Completion check
- Previous and next links
- Both Bash and PowerShell commands

Document that PCA and archetypal analysis answer different geometric questions and that neither names a cause.

## 8. Tests and documentation gates

Add focused unit, integration, and documentation tests:

- Frozen model projection is non-mutating
- Refits are isolated from the frozen fit
- PCA report fields remain backward compatible
- Archetype adapter is dependency-gated
- Inside/outside/status values are stable
- Sidecar and caller-impact joins retain UTC and local time
- HTML and Markdown structures match
- No stale or broken links
- All new commands exist in `pyproject.toml`
- New report fields are synchronized between code and HTML schema reference

## 9. Validation sequence

1. Run synthetic unit tests for frozen and refit behavior.
2. Run documentation tests and Ruff.
3. Replay the saved chaos evidence if available.
4. Execute a short live Module 5 smoke with explicit pre-arm training.
5. Compare old and refit coefficients, threshold, and bin classifications.
6. Check the existing chaos judge against the new geometric report.
7. Run the full offline suite and live workflow where applicable.

## Delivery order

1. Freeze and reopen PCA state.
2. Frozen-versus-refit comparison report.
3. Frozen-PCA lesson and Module 5 HTML/Markdown content.
4. Optional archetypal-analysis adapter and page.
5. Mechanism diversity report and notebook section.

The first delivered result should answer: **What changed because later data was projected into a frozen old convention versus allowed to rebuild the space?**

Do not move into new methods until that distinction is correct.
