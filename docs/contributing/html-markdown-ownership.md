# HTML and Markdown ownership

PCA Lab uses Markdown and HTML for different purposes. Keep them synchronized without copying the entire lesson into both formats.

## Source of truth by content

| Content | Source of truth | HTML/Markdown use |
|---|---|---|
| Setup and command details | Markdown reference pages | HTML links to setup and command pages; copies a short command only when the browser learner needs it |
| Learner question and two-pass prompt | Markdown lesson plus HTML keyed text | Both should name the same question and evidence |
| Run card | Markdown module/lesson pages and HTML index/lesson | Both use the same stack, load, scenario, feature set, and stop actions |
| Recorded evidence numbers | CSV and JSON evidence, plus Python simulations | Markdown and HTML quote the same rounded values and units |
| Raw service explanation | Markdown method pages | HTML help may provide a short summary and link to the method |
| Facilitator guidance | Markdown facilitator pages | HTML can include a short review section, but not duplicate the full guide |
| Translation strings | HTML keyed `data-key` catalogs | Markdown explains process and terms; it does not duplicate all translated text |
| Navigation | Markdown documentation index and HTML module indexes | HTML and Markdown must lead to the same learner path |

## When to edit Markdown

Edit Markdown for:

- Long setup instructions
- Complete scenario timelines
- Detailed command examples
- Facilitation and recorded-example explanations
- PCA math and MLOps method guides
- Reports and implementation maintenance

Markdown lessons should remain the detailed source for learners and maintainers.

## When to edit HTML

Edit HTML for:

- Portable browser-first lessons
- First-pass and second-pass prompts
- Optional hints and reveals
- Save-as-text or answer-recording controls
- Module indexes and lesson navigation
- A short run card or scenario summary

HTML should not become the only place where a learner can find a complete setup or command sequence.

## Synchronization rule

Before changing a shared value:

1. Identify the source of truth.
2. Update HTML and Markdown references if labels or units change.
3. Update evidence JSON/CSV or the Python simulation if numbers change.
4. Add or update a synchronization test.
5. Run documentation, notebook, localization, and prediction tests.

## Module 0 exception

Module 0 has keyed HTML catalogs and a localize tool. HTML is the source of the interactive exercise structure and keyed learner strings. Markdown is the source for facilitator and reproduction instructions.

Do not edit recorded evidence by hand unless the source run or simulation is being corrected.

## Cross-links

Use relative Markdown links in Markdown.

Use local relative links in HTML.

When a page moves:

- Update module indexes.
- Update previous/next links.
- Update tests that check paths.
- Preserve one redirect or compatibility link if downstream users rely on the old path.
