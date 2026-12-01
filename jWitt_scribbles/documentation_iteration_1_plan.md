# Documentation Iteration 1 Plan

## Decision

Build the new documentation structure first, then refactor the README.

The README should become a concise front door after the new paths have been tested. Changing the README first would either duplicate the current material or make incomplete new paths responsible for navigation too early.

The first iteration should establish a maintainable documentation system, not rewrite every lesson. Module pages and the existing method pages remain unchanged unless a link or definition is inaccurate.

## Iteration Goal

Help a learner answer four questions within a few minutes:

1. Which experience should I use?
2. What prerequisites do I need?
3. What should I observe before opening the explanation?
4. How do I revisit the evidence and explain a result?

## What Iteration 1 Builds

### 1. Documentation landing page

Create a documentation index that separates:

- Start here
- Learn PCA
- Run a live exercise
- Use a recorded exercise
- Read and compare reports
- Operate or extend the lab
- Find command and troubleshooting reference

The landing page should not summarize the entire repository. It should route visitors to a short next step.

Recommended starting location:

```text
docs/README.md
```

It should include:

- A browser-only and recorded option
- A Docker-based live option
- A synthetic or offline Python option
- Links to Module 1 before later modules
- Links to the glossary and report anatomy

### 2. Learner experience chooser

Create one page that helps a learner choose an experience without exposing the whole command surface.

Recommended route:

```text
docs/start/choose-an-experience.md
```

The page should compare experiences by:

- Time required
- Docker required
- Live or recorded
- Technical preparation
- Learning question
- Best starting audience

Candidate experiences:

- First-on-call recorded exercise
- Module 1, lesson 1
- Synthetic analysis
- Module 1, lesson 2
- Modules 2–4

The chooser should end with one primary action and one alternative. It should not present every module as equally suitable for a first visit.

### 3. Setup page

Move first-time setup out of the README and module lessons into a single prerequisite page.

Recommended route:

```text
docs/start/live-prerequisites.md
```

Content:

- Supported operating systems
- Required tools
- Docker and memory requirements
- PowerShell versus Bash behavior
- First boot and image download
- Port override configuration
- Status and health checks
- A clear "when you are ready" checklist

The page should link to the existing bootstrap scripts but not duplicate their implementation details.

### 4. Quick-start page

Create a short live path that leads directly to Module 1.

Recommended route:

```text
docs/start/quickstart.md
```

The quick-start should use the existing stack commands and contain:

- Start
- Status
- Generate load
- Run the scenario
- Analyze
- Find one result
- Stop or keep the run

The existing [quickstart stub](/repos/PCA_Lab/docs/quickstart.md) should become this page or redirect to it. It should not contain setup details or all module commands.

### 5. Canonical glossary

Create a glossary for terms that have several names or meanings in the repository.

Recommended route:

```text
docs/concepts/glossary.md
```

Canonical terms should include:

| Term | Canonical meaning |
|---|---|
| Measurement | One raw Prometheus value with units |
| Metric | A Prometheus time series |
| Feature | A metric or derived series used by a model |
| Descriptor | Lab name for a feature |
| Sample | One row at one timestamp |
| Row | Data-table representation of samples |
| Baseline | Known-normal rows used to fit a model |
| Chapter | Named run interval with an explicit role |
| Fault | An injected change that ends in the manifest's fault labels |
| Regime | A healthy or scheduled operating state |
| Reconstruction error | Squared residual between a standardized reading and its reconstruction |
| Score | Lab output with the reconstruction-error value and anomaly flag |
| In-flight | Requests started but not completed |
| Held-out normal | Unlabeled, non-baseline samples used for evaluation |

The glossary should distinguish implementation names from learner-facing names. For example, the data column `inflight` can still link to the glossary's request-in-flight definition.

### 6. Report anatomy

Create a report guide that explains the artifacts as one evidence system.

Recommended route:

```text
docs/reports/report-anatomy.md
```

The page should explain:

- Grafana as the live view
- `<run_id>.json` as the run context
- `summary.json` as model settings and chapter results
- `scores.csv` as row-level evidence
- `recon_error.png` as score over time
- `raw_metrics.png` as underlying measurements
- `pca_scree_scatter.png` as component and variance context
- The notebook as an interactive repetition

For each artifact, explain:

- What to open
- Which question it answers
- Which timestamp to use
- Which unit or flag to inspect
- What it does not prove

The guide should include a short traceability example:

1. Choose a local timestamp
2. Find the UTC run ID
3. Open the matching report
4. Find the nearest row in `scores.csv`
5. Compare the raw measurement in Grafana or `raw_metrics.png`
6. Read the baseline and threshold in `summary.json`
7. Return to the original question

### 7. Command reference

Create a concise command reference for the commands learners and maintainers actually use.

Recommended route:

```text
docs/reference/commands.md
```

Organize commands by:

- Start and stop a stack
- Generate load
- Run scenarios
- Analyze results
- Open notebooks
- Run tests
- Reset data

Keep `lab.sh` and `lab.ps1` examples side by side. Point implementation details and advanced flags to dedicated sections instead of repeating the full CLI in module pages.

Advanced PCA flags may be linked rather than fully repeated until a dedicated analysis-reference page is written in a later iteration.

### 8. Troubleshooting page

Move recurring operational failures into one reference page.

Recommended route:

```text
docs/reference/troubleshooting.md
```

Include sections for:

- Docker not running
- Port conflicts
- Prometheus targets down
- Prometheus has too little data
- Wrong run or time window
- Synthetic fallback
- Baseline fallback
- Missing report files
- Wrong stack or wrong feature set
- PowerShell execution policy
- Shell permission errors
- uv PATH problems
- Proxy and image pull problems
- Complete reset

Troubleshooting entries should identify:

- The symptom
- A likely cause
- A safe next check
- A reset or recovery command

## Documentation Style Rules

Iteration 1 should use these rules across the new files:

- Lead with the learner question.
- Use one canonical name for one concept.
- Define a term once, then link to the glossary.
- Put a unit beside every raw learner measurement.
- Distinguish UTC run IDs from local display clocks.
- Put commands beside the action they perform.
- Separate setup from interpretation.
- Keep theory on demand.
- Mark recorded examples as examples, not expected results.
- Include the evidence needed to complete the lesson.
- Use linked Markdown rather than unexplained bare paths.

## README Scope for Iteration 1

The README should remain unchanged during construction of the new documentation except for links that are known to be wrong or obvious redirects.

Do not begin a full README rewrite until:

- The documentation index exists
- The setup and chooser pages exist
- The quick-start follows one tested path
- The glossary has canonical terms
- The report-anatomy page agrees with actual artifact names
- Internal links in the new pages have been checked

Once those pages work, refactor the README into:

1. Project one-sentence purpose
2. Which result or behavior the lab teaches
3. A path chooser
4. A two-pass learning explanation
5. Live quick start
6. Module index
7. Offline and recorded option
8. Links to setup, reports, command reference, and troubleshooting
9. Repository layout
10. Development and test links

The detailed setup, command catalog, full module descriptions, troubleshooting, and feature matrix should move or link out. The README should route rather than repeat.

## Work Sequence

### Step 1: Inventory and canonical names

Create a term inventory from:

- The README
- Module overview pages
- Lesson pages
- Method pages
- CLI help
- Report schema
- PromQL feature names

Record the canonical:

- Learner-facing name
- Implementation name
- Unit
- Source view
- Related report artifact

This step prevents new pages from introducing one more vocabulary system.

### Step 2: Add the documentation entry system

Create:

- `docs/README.md`
- `docs/start/choose-an-experience.md`
- `docs/start/live-prerequisites.md`
- `docs/start/quickstart.md`
- `docs/concepts/glossary.md`
- `docs/reports/report-anatomy.md`
- `docs/reference/commands.md`
- `docs/reference/troubleshooting.md`

Use current verified commands and filenames only. Do not promise new features or reorganizations that are not implemented.

### Step 3: Add one discovery bridge

Before changing the README, add a short bridge from the existing README's first four sections to the new documentation entry.

The bridge may be one callout or one "Choose how to use the lab" block:

```markdown
## Choose your path

- To learn offline: ...
- To run the first live lesson: ...
- To find commands and troubleshooting: ...
- To understand PCA and reports: ...
```

This is a navigation test, not a README rewrite.

### Step 4: Verify the learning paths

Check the following end-to-end:

- Offline exercise
- Synthetic analysis
- Module 1 setup and quick start
- Module 1 report anatomy
- Glossary definitions used by the live lesson
- Bash command path
- PowerShell command path
- Troubleshooting recovery paths

The live Docker path should be verified when Docker is available. The documented run is not complete if a command, port, report name, or file link is unverified.

### Step 5: Refactor the README

After the new docs work and all new links pass:

1. Replace the README introduction with a concise purpose and audience statement.
2. Add a primary documentation-path chooser.
3. Add a short Module 1 live quick start.
4. Add one module table that links to module overview pages.
5. Move setup detail to the setup page.
6. Move troubleshooting detail to the troubleshooting page.
7. Move PCA method detail to the concept and method pages.
8. Keep an intentionally small repository-layout section.
9. Remove or redirect outdated single-page stubs.

The README should be judged by whether a new visitor can reach the correct next page, not by how much repository knowledge it repeats.

## Deferred Until Iteration 2

Do not include the following in Iteration 1:

- Rewriting all module lessons
- Rewriting all PCA method material
- A full schema generator for reports
- A new documentation framework or static site generator
- A large diagrams system
- A platform-specific tutorial for every module
- Adding another analysis method
- Rewriting every command example in old module pages
- Automated documentation snapshots

These items are important, but they should follow a working landing page and report model.

## Acceptance Criteria

Iteration 1 is complete when:

- A learner can choose an offline, synthetic, or live path from one page.
- A first-time live learner can reach prerequisites and a single verified quick-start path.
- One canonical glossary exists and new pages use it.
- A report-anatomy page maps every learner-facing artifact to the evidence it supports.
- A command and troubleshooting reference is discoverable without reading all modules.
- Every internal link in the new files works.
- Bash and PowerShell examples are visibly paired or have a clear platform selector.
- Module 1 still remains the recommended first live experiment.
- The README refactor is smaller and more navigational than the old README.
- Module lesson content is not rewritten merely for stylistic consistency.

## Validation

Before and after the README refactor:

- Run a Markdown link check across the new documentation.
- Open each first-visit page in a plain Markdown viewer or local browser.
- Verify all file and artifact names used in examples.
- Verify the Docker quick start with the current stack if Docker is available.
- Verify synthetic or offline mode without Docker.
- Verify the browser-only exercise.
- Review the new pages against AGENTS.md:
  - Does it identify a learner question?
  - Can the learner observe first?
  - Can they choose help?
  - Do they return to the same evidence?
  - Are clocks and units clear?
  - Is a human decision distinct from automation?

## Deliverable at the End of Iteration 1

The repository should have:

- A clear documentation entry point
- A short learner experience chooser
- One setup page
- One quick-start page
- A canonical glossary
- A report-anatomy guide
- Command and troubleshooting references
- A smaller, routing-oriented README

The result should make the existing lessons easier to find and follow without pretending that every module has already been rewritten.
