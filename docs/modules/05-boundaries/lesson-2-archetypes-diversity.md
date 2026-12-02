# Module 5, lesson 2: archetypes and diversity

**Type:** Optional experimental lesson
**Previous:** [Lesson 1: Frozen versus refit](lesson-1-frozen-boundary.md)
**Next:** [Module 5 overview](README.md)
**Browser lesson:** [Archetypes and diversity HTML](lesson-2-archetypes-diversity.html)

## The learner question

Can later rows stay inside a historical mixture boundary, and does the observed mechanism set look broad or specialized?

## Run card

| Setting | Value |
|---|---|
| Optional package | `partipy` |
| Archetype command | `uv run sre-archetypes --source synthetic --compare-refit --n-archetypes 3` |
| Diversity source | Morning chaos sidecar |
| Diversity command | `uv run sre-chaos-diversity --run latest --reports-dir reports/module5-diversity` |
| Output | `archetype_scores.csv`, `diversity.json`, frozen/refit archetype JSON |

## What you need

- The frozen-PCA lesson completed.
- `partipy` installed as an optional extra.
- A recorded or live chaos sidecar for mechanism diversity.

Install the extra without making it a requirement for the rest of PCA Lab:

```powershell
uv pip install -e ".[archetypes]"
```

```bash
uv pip install -e ".[archetypes]"
```

## 1. First pass: fit and project archetypes

Run the synthetic comparison:

```powershell
uv run sre-archetypes --source synthetic --compare-refit --n-archetypes 3 --reports-dir reports/module5-archetypes
```

```bash
uv run sre-archetypes --source synthetic --compare-refit --n-archetypes 3 --reports-dir reports/module5-archetypes
```

Record:

- The frozen archetype fingerprint.
- One row's `mixture_residual`.
- One `top_archetype` and its mixture weight.
- Whether `boundary_status` is `inside`, `on`, `outside`, or `no-score`.

Do not interpret an outside result as a named service mechanism.

## 2. Read mechanism diversity

For a recorded morning chaos run:

```powershell
uv run sre-chaos-diversity --run latest --reports-dir reports/module5-diversity
```

```bash
uv run sre-chaos-diversity --run latest --reports-dir reports/module5-diversity
```

Read:

- `distinct_mechanisms`
- `dominant_mechanism`
- `mechanism_fractions`
- `caller_impact_bins`
- `mechanism_coverage_fraction`
- `diversity_status`

The status is derived from sidecar draws. It is independent of the PCA or archetype fit.

## Where help is

- [Archetype boundary explanation](../../../jWitt_scribbles/possible_future_module_partti-archetypal-analysis-explanation.md)
- [Archetype boundary and new-data note](../../../jWitt_scribbles/note-archetype-boundary-and-new-data.md)
- [Chaos judge](../../../src/sre_pca/chaos_judge.py)
- [Diversity implementation](../../../src/sre_pca/diversity.py)
- [Module 5 explorer notebook](../../../notebooks/module5_explorer.ipynb) for mixture weights, projected polytopes, residual timelines, and co-occurrence

## 3. Second pass: connect geometry to evidence

Return to the same timestamp and answer:

- Did the frozen archetype boundary remain inside or move outside?
- Did the refit move the archetypes and residual?
- Did that bin have caller impact?
- Did the sidecar name a mechanism that could explain it?
- Did the hour look specialized or mixed?

An outside polytope is a geometric fact. It does not name a cause. The chaos judge and raw measurements remain separate evidence.

## When you are done

You are complete when you can:

- Distinguish a mixture residual from reconstruction error.
- Explain why a bulk refit can move archetypes.
- Explain one sidecar mechanism count.
- Name at least one result that remains uncertain.
