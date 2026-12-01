# Documentation Evaluation and Improvement Plan

## Executive Summary

The repository has strong educational material, but it currently presents that material as a collection of useful pages rather than a clear learning system.

The core strength is the two-pass structure:

1. Observe an experiment and form an initial explanation.
2. Revisit the same evidence after reading help.

That pattern is repeated consistently across [Module 1](/repos/PCA_Lab/docs/modules/01-one-service/README.md), [Module 2](/repos/PCA_Lab/docs/modules/02-dependencies/README.md), [Module 3](/repos/PCA_Lab/docs/modules/03-regimes/README.md), and [Module 4](/repos/PCA_Lab/docs/modules/04-morning/README.md). The problem is not lack of explanation; it is that explanations are hard to discover and difficult to navigate.

## Intended Use

The repository appears to support four audiences:

- **New learners** who may not know PCA or SRE terminology.
- **Live workshop participants** who start Docker, generate traffic, inject faults, and inspect reports.
- **Recorded-exercise facilitators** who need a browser-only, reproducible handoff.
- **Repository maintainers** who are adding experiments, metrics, models, and reports.

The intended progression is sensible:

- Start with one service.
- Add dependencies.
- Distinguish healthy regimes from incidents.
- Investigate a multi-service pipeline.
- Repeat the experiment using a live or future detector.

The [PCA method guide](/repos/PCA_Lab/docs/modules/01-one-service/en-US/pca-method.md), [math practice](/repos/PCA_Lab/docs/modules/01-one-service/en-US/pca-math.md), and [MLOps guide](/repos/PCA_Lab/docs/modules/01-one-service/en-US/pca-mlops.md) cover this progression well.

## Actual User Experience

### Repository landing

The [README](/repos/PCA_Lab/README.md) is useful but contains too many jobs:

- Installation
- Project overview
- Four complete module catalogs
- Live operation
- PCA theory
- Reports
- Notebooks
- Troubleshooting
- Optional MLOps
- Repository layout

A new visitor must determine the recommended path before reaching the first action. The README has substantial detail, but it is not a landing page with clear routing.

### Live learners

The live lesson pages provide the strongest actual experience:

- Clear terminal commands
- Named scenario chapters
- Explicit observations
- Specific report files
- First-pass and second-pass prompts
- A stop or cleanup step

However, a learner must coordinate:

- Docker
- Two terminals
- Load duration
- Scenario timing
- Stack selection
- Feature selection
- Run manifests
- Report directories
- Grafana versus report-local timestamps
- Baseline and feature assumptions

The first lesson in [single faults](/repos/PCA_Lab/docs/modules/01-one-service/lesson-1-single-faults.md) is reasonably linear, but later lessons assume familiarity with earlier concepts and the analysis output.

### New or nontechnical learners

The [first-on-call exercise](/repos/PCA_Lab/docs/first-on-call/en-US/index.html) is a good low-barrier entry, but it is not presented as the primary starting experience. The README initially mentions it after the live setup and module commands.

The [PCA math guide](/repos/PCA_Lab/docs/modules/01-one-service/en-US/pca-math.md) is accessible and concrete. It would be more effective if linked from the exact observation or unknown term that prompted it rather than primarily from the end of a lesson.

### Report readers

The report experience is traceable but fragmented:

- Images in `reports/`
- Data in `scores.csv`
- Metadata in `summary.json`
- Run context in `reports/runs/<run_id>.json`
- Interpretation in lesson-specific Markdown
- Live views in Grafana

The browser report reader helps offline users, but live users must infer how these artifacts fit together. A short “report anatomy” page would reduce this uncertainty.

### Maintainers

The repository has substantial implementation context, but the documentation has no stable content model for adding another:

- Analysis method
- Feature set
- Scenario
- Stack
- Chapter
- Report
- Visualization
- MLOps step

As a result, adding a concept may require corresponding updates across Markdown, CLI help, report output, dashboards, tests, and historical examples.

## Documentation Weaknesses

### 1. The README is an encyclopedia

It mixes the project overview, tutorial, command reference, troubleshooting guide, experiment catalog, and roadmap. It should link to those parts rather than contain all of them.

### 2. Discovery is weak

The repository has moved stubs for [quickstart.md](/repos/PCA_Lab/docs/quickstart.md) and [long-run.md](/repos/PCA_Lab/docs/long-run.md), but no central documentation index.

The module structure is discoverable through README links, but concepts, reports, command flags, and exercises are not organized under consistent labels.

### 3. Terminology is explained at multiple depths

The same ideas have several names:

- Measurement, descriptor, feature, series
- Fault, event, regime, chapter
- Window, run, fit, baseline
- PC, direction, loading, component score
- Reconstruction error, SPE, score
- Held-out normal, recovery, after-run sample
- In-flight, in-flight gauge, one-minute average

A glossary with canonical terms and lab-specific meanings would remove much confusion.

### 4. Setup and lesson content are not separated

Machine setup, Docker troubleshooting, scenario execution, PCA interpretation, and MLOps planning are all needed by different users at different times. Combining them forces learners to decide what to read while they are already trying to run a stack.

### 5. Commands have too many variants

The Unix and PowerShell commands are paired correctly, but there is substantial repetition:

- `up`
- `up-dependencies`
- `up-morning`
- Feature-specific analysis commands
- Recorded-run commands
- Different report directories
- Different load scripts
- Platform-specific environment variables

A command reference and copyable run card would be easier to scan than repeated tables.

### 6. Exact recorded results dominate some lessons

Recorded examples are valuable, but several lesson pages reveal one run's exact result prominently. It should be clear that this is an example to open after the learner's first pass, not the expected result for every run.

### 7. Concept order varies

Some pages define terms immediately. Others introduce units and code names while explaining a later command. The method guide is deep, but not every learner needs the full formula before running the first experiment.

A consistent sequence is needed:

1. The service question
2. One observable
3. The relevant units
4. The relevant report view
5. The PCA interpretation
6. Assumptions and limitations
7. A next check

### 8. Cross-platform instructions are difficult to scan

The content is accurate but often alternates Bash and PowerShell in close succession. Better routing would let learners select their operating system once and receive a consistent copyable page.

### 9. Future concepts will multiply the current structure

Adding methods such as Isolation Forest, Hotelling's T², forecasting, or change-point detection could make the current README and module pages unwieldy unless a repeatable documentation template exists.

## Proposed Information Architecture

```text
docs/
  README.md                 Documentation landing page
  start/
    choose-an-experience.md
    offline-first.md
    live-prerequisites.md
    quickstart.md
  concepts/
    glossary.md
    pca.md
    reconstruction-error.md
    baselines.md
    regimes.md
    dependencies.md
    seasonality.md
    data-quality.md
  lessons/
    module-1/
    module-2/
    module-3/
    module-4/
  reports/
    report-anatomy.md
    summary-schema.md
    scores-schema.md
    manifests.md
    grafana.md
  reference/
    commands.md
    feature-sets.md
    fault-catalog.md
    ports-and-stacks.md
    troubleshooting.md
  operations/
    benchmark.md
    recording-models.md
    live-exporter.md
    mlops.md
  contributing/
    documentation-style.md
    lesson-template.md
    adding-a-method.md
```

This is not necessarily the final repository layout. It is an organization for separating entry points, concepts, lessons, outputs, and implementation guidance.

## Recommended Writing Style

Use short, consistent lesson sections:

```markdown
# Lesson

## The question
What the learner will investigate.

## Before the lesson
Prerequisites, resources, duration, and stack.

## 1. Observe
Start the scenario and identify raw evidence.

## 2. Investigate
Run the analysis and inspect the report.

## 3. Read the method
Open only the help needed for the current question.

## 4. Revisit
Compare with the original timestamp and revise the explanation.

## When you are done
A measurable completion checklist.

## Stop and clean up
Commands for preserving or deleting the run.

## Recorded example
An optional result, clearly labeled as one run rather than a prediction.
```

Each concept page should begin with:

- What it means
- What question it answers
- What evidence it uses
- How to see it in the lab
- What it does not prove
- Where to learn more

## Content for the Live Run Card

Each long lesson should have a compact run card:

- Run ID
- UTC or local clock
- Stack
- Load script
- Scenario profile
- Feature set
- One analysis command
- Baseline rule
- Grafana dashboard
- Report directory
- Stop command
- Required observation
- Completion evidence

This could replace some repeated setup tables and make switching platforms easier.

## Documentation Template for Future Analysis Concepts

Every new analysis concept should document:

- The operational question it addresses
- The raw telemetry required
- Units and feature names
- Baseline assumptions
- Training window
- Scoring calculation
- Report outputs
- Threshold or parameter choices
- Healthy comparison window
- Incident comparison window
- Missed, false-positive, and ambiguous outcomes
- A replay procedure
- Data-leakage risks
- Limitations
- Human decision supported
- Human decision not supported
- Tests or benchmark data

This would help the repository remain an experimental platform rather than becoming a series of isolated demonstrations.

## Improvement Iteration Plan

### Iteration 1: Navigation and entry

**Deliverables**

- Add a documentation landing page.
- Reduce the README to a project overview plus strong entry-point routing.
- Separate setup, tutorials, reference, and troubleshooting.
- Mark the offline exercise as one possible first step.
- Add a glossary.
- Remove or redirect stale moved pages.
- Add one report-anatomy page.

**Completion criteria**

- A new learner can choose an offline or live path in under one minute.
- A new learner can find setup, first lesson, report guide, and glossary without searching.
- Every module has a one-page entry from the documentation landing page.
- No placeholder or moved stub is presented as active documentation.

### Iteration 2: Rebuild the first lesson

Use Module 1 as the documentation standard.

**Deliverables**

- Rewrite the single-fault lesson around the two-pass pattern.
- Add a concise run card.
- Replace repeated command explanations with a command-reference link.
- Separate live setup from report interpretation.
- Link the exact report view to the corresponding concept.
- Label recorded results as examples.

**Completion criteria**

- A new learner can complete the first lesson using only one page and the report-anatomy page.
- The completion check uses timestamp, raw measurement, units, and one fact about the calculation.
- The first pass can be completed before concept detail is revealed.

### Iteration 3: Normalize modules and concepts

**Deliverables**

- Apply the lesson template to Modules 2–4.
- Consolidate shared setup and teardown.
- Create a canonical glossary.
- Add diagrams for:
  - Load and scenario timing
  - UTC run IDs and local Grafana clocks
  - Data flow from service to report
  - Baseline versus held-out versus after-run samples
- Move detailed math to method pages.

**Completion criteria**

- Lessons use the same section names and completion language.
- Shared terms have only one canonical definition.
- Commands and artifact names are consistent.

### Iteration 4: Add reference and method infrastructure

**Deliverables**

- Generate or organize CLI flag documentation.
- Document all feature sets.
- Document report schemas.
- Document fault types and scenario profiles.
- Document installation and port overrides.
- Add cross-links from report fields to their implementation.

**Completion criteria**

- Every CLI flag has a one-sentence purpose and an example.
- Every feature set identifies its source metrics and intended lesson.
- Report fields are documented once and reused in lesson pages.
- Module maintainers can add a method without guessing where to document it.

### Iteration 5: Add documentation quality checks

**Deliverables**

- Check local Markdown links.
- Check cross-platform command examples.
- Check broken anchors.
- Compare feature names in docs and PromQL.
- Validate report examples against the current schema.
- Add a lesson-template test.
- Add optional live documentation smoke tests.

**Completion criteria**

- Pull requests cannot introduce broken internal links.
- Known report and manifest fields match documentation examples.
- Module pages include required sections.
- Recorded examples identify whether they came from a live or synthetic run.
- Live-only instructions are clearly separated from offline tests.

## Recommended Starting Scope

Start with:

1. Documentation landing page
2. README simplification
3. Glossary
4. Report-anatomy page
5. Module 1 template
6. Stale-link cleanup
7. A maintained command reference

Do not rewrite all module pages at once. Module 1 should become the reference pattern, and later modules should be converted only after that pattern is validated with a learner or facilitator.

## Overall Documentation Goal

The result should help a learner answer four questions quickly:

1. **Which exercise matches my goal?**
2. **What do I need to run it?**
3. **What should I observe before learning the answer?**
4. **How do I revise and explain what I observed?**

## Alignment with the Repository Agent Instructions

### Overall assessment

The repository's agent instructions are strongly aligned with the repository's actual educational intent. They capture a coherent philosophy that is visible throughout the lessons:

- Teach PCA as evidence for an SRE investigation, not as an end in itself.
- Begin with observation and uncertainty.
- Introduce help only when it answers a learner's question.
- Revisit the same run and revise the explanation.
- Keep clocks, units, metric names, and fault labels consistent.
- Automate repeatable checks, but keep human judgment at the service decision.

The implementation is more mature in its learning philosophy than in its information architecture. In other words, the repository usually knows what good learning looks like, but its documentation organization does not yet make that learning path as easy to find or follow as it could be.

### Principle-by-principle alignment

#### Purpose: highly aligned

The agent instructions say PCA Lab teaches SREs to explain service behavior and judge whether PCA helped. The repository implements that purpose through request success, latency, capacity, dependencies, regimes, and pipeline behavior.

The README and module lessons consistently ask operational questions rather than merely asking learners to recognize a chart. [Module 1](/repos/PCA_Lab/docs/modules/01-one-service/README.md) asks about ordinary fault windows. [Module 2](/repos/PCA_Lab/docs/modules/02-dependencies/README.md) asks where the cause appears. [Module 3](/repos/PCA_Lab/docs/modules/03-regimes/README.md) asks whether healthy busyness looks incident-like. [Module 4](/repos/PCA_Lab/docs/modules/04-morning/README.md) asks when pipeline work is normal or failing.

This is one of the strongest areas of alignment.

#### Two-pass learning: strongly aligned in lessons, weakly aligned in navigation

Most live lesson pages explicitly or structurally follow the two-pass pattern:

- A first-pass observation and question
- A help section for the learner's question
- A second-pass return to the same run and measurements
- A completion condition based on supported explanation

The [single-fault lesson](/repos/PCA_Lab/docs/modules/01-one-service/lesson-1-single-faults.md), dependency lessons, regime lessons, and morning lessons show this structure repeatedly.

The offline [first-on-call exercise](/repos/PCA_Lab/docs/first-on-call/en-US/index.html) also delays help and asks for an initial observation.

Where alignment weakens is discoverability and consistency:

- The two-pass pattern is not named or summarized in one canonical learner guide.
- [The README](/repos/PCA_Lab/README.md) exposes commands and recorded results before giving the learner a short explanation of the learning sequence.
- Module overview pages sometimes reveal exact recorded results before the learner has run or chosen an observation.
- Help links are present, but their relationship to a specific question is not always canonical.

The pattern is implemented, but it is not yet an easy-to-reuse documentation architecture.

#### Help when a question arises: mostly aligned

The repository uses several forms of optional help:

- `<details>` sections for question-specific hints
- Links to the PCA method guide
- The math practice page
- The MLOps guide
- Recorded examples hidden behind the second-pass section

This is close to the agent instructions. A learner can usually begin with an observation instead of reading all the underlying theory.

One improvement is needed: several help pages are reached only from the end of the lesson or from a broad README link. They are not consistently linked from the exact term, unit, report control, or contradictory result that prompted the question.

#### Learner-level writing: partly aligned

The lessons define important terms when they are operationally needed. Units and commands are usually present in the same step as the observation.

The writing is less consistent at the conceptual boundary:

- "Feature," "descriptor," "measurement," "series," and "column" are used for the same general concept.
- "Sample," "row," "bin," "time point," and "chapter" are used in different contexts.
- "Fault," "regime," "chapter," "event," and "level shift" are described rather than canonically classified.
- Some method pages are substantially more advanced than the learner pages around them.
- Some paragraphs contain implementation details before the learner knows the question they answer.

The repository is broadly suitable for a learner comfortable with basic arithmetic and graphs, but it depends on a glossary and repeated context that do not currently exist.

#### Traceability: strongly aligned

This is one of the strongest areas.

The repository consistently distinguishes:

- Local clocks for Grafana and learner-facing displays
- UTC run IDs for manifests and replay
- Prometheus query windows
- Scenario chapter boundaries
- Stored JSON and saved reports

The [run manifest implementation](/repos/PCA_Lab/src/sre_pca/runs.py), [analysis CLI](/repos/PCA_Lab/src/sre_pca/cli.py), and lesson pages generally preserve the same run, time window, and units.

The remaining issue is that traceability is implemented across many places rather than explained in one clear "how to trace a result" guide. That makes it possible for a learner to remember that traceability matters but not know how to use every artifact.

#### Reporting and operational decisions: strongly aligned

The [PCA method guide](/repos/PCA_Lab/docs/modules/01-one-service/en-US/pca-method.md) repeatedly connects the model to:

- Request success
- Latency
- Capacity
- Raw telemetry
- The need for logs and traces
- Human judgment

The MLOps material in [pca-mlops.md](/repos/PCA_Lab/docs/modules/01-one-service/en-US/pca-mlops.md) also distinguishes automation from on-call judgment.

The repository does not overclaim PCA as a root-cause answer. It frequently says that a score suggests where to look or what remains uncertain.

#### Extending the repository: partly aligned

The module structure demonstrates the intended extension behavior:

- Module 1 establishes PCA on one service.
- Module 2 adds dependencies.
- Module 3 adds regimes.
- Module 4 adds a pipeline.

Each module identifies a distinct question that is not merely another fault exercise.

However, repository maintainers do not yet have a prominent, maintained authoring template covering:

- The learner question
- The observation
- The hint
- The second-pass evidence
- Feature additions
- Scenario additions
- Report fields
- Recorded examples
- Live and offline validation

[AGENTS.md](/repos/PCA_Lab/AGENTS.md) supplies this guidance to agents, but the repository itself has no equivalent learner-facing or maintainer-facing content structure.

#### Automation and repeatable checks: aligned in intent, incomplete in operation

The repository uses manifests, deterministic synthetic data, benchmark tests, offline pytest coverage, and live test markers.

It meets the agent instructions more strongly than a typical teaching repository:

- Results are reproducible
- Inputs can be saved
- Report files can be compared
- Human decision points are explicit

There are still maintenance gaps:

- No visible CI workflow
- Live tests are excluded from the default suite
- Documentation links and lesson structure are not checked automatically
- The live exporter is experimental rather than production-ready

These gaps do not indicate misalignment in intent. They indicate that the automation described in the agent instructions has not yet been fully implemented for documentation quality.

### Where instructions and repository content differ

#### 1. Agent guidance is clearer than repository navigation

The agent instructions state a precise learning purpose and two-pass process. The repository still requires the learner to synthesize that process from multiple module and method pages.

**Alignment:** high on values, medium on discoverability.

#### 2. Agent guidance requires optional help

The repository generally does this with details and second-pass pages.

The README does not always preserve optionality. It contains a large amount of setup, method, operational, and future-work information in one place. A learner who starts there must decide whether to read each section.

**Alignment:** high for lessons, medium for landing documentation.

#### 3. Agent guidance requires a learner-complete explanation

The module README files include completion criteria. Several lesson pages do too.

Recorded examples are sometimes presented prominently before a learner starts the second pass. The exact result can become a remembered answer instead of evidence to compare.

**Alignment:** high on criterion, medium on pacing.

#### 4. Agent guidance requires consistent clocks and units

The implementation and lesson language are consistent in concept.

The same report is described across Grafana, the CLI, notebooks, JSON, and Markdown, but no single report-anatomy or clock-and-unit guide makes that consistency visible.

**Alignment:** high in implementation, medium in explanation.

#### 5. Agent guidance requires review of live or recorded evidence

The offline tests and live test suites exist. The previous repository review confirmed an offline test pass and lint pass, but no Docker live run was performed.

Documentation changes should also verify links and calculations. The repository has localization tests but no visible general broken-link or documentation-consistency check.

**Alignment:** medium until documentation review automation is added.

### Existing strengths worth preserving

1. **The two-pass learning pattern should remain the core design principle.**
2. **The "I don't know yet" and missed-result framing is valuable.**
3. **Run manifests and local-clock/UTC separation are strong foundations.**
4. **Recorded exercises support low-resource, no-Docker learning.**
5. **MLOps material clearly separates automated checks from on-call judgment.**
6. **Module 1–4 sequencing turns PCA from a single demonstration into a set of progressively distinct investigations.**
7. **The method guide connects mathematics to operational observations.**

### Main misalignments

1. **Landing-page organization does not reflect the learning sequence.**

   The README is closer to a project manual than a learner entry point.

2. **The learning architecture is implicit.**

   It is visible across lessons but is not a reusable documented pattern.

3. **Concept vocabulary is not normalized.**

   Learners encounter several names for the same object or value.

4. **Report artifacts are not explained as one system.**

   Grafana, manifest, CSV, JSON, images, and notebooks are traceable but dispersed.

5. **Recorded examples do not consistently preserve answer optionality.**

   The best examples are hidden behind details or second-pass sections. Some module overviews reveal one run's outcome too early.

6. **Future-analysis documentation is not templated.**

   AGENTS.md defines the principles for agents, but maintainers need the same structure in repository documentation.

### Recommended alignment targets

Use the following measures for future documentation work:

| Area | Target |
|---|---|
| Mission | Every lesson names the learner question before the command or fault |
| First pass | Every exercise asks for timestamp, raw measurement, units, and an initial explanation or question |
| Optional help | Every hint is linked from a question or observation it can help answer |
| Second pass | Every exercise returns to the same run, window, and measurement |
| Completion | Every lesson requires evidence, one calculation fact, uncertainty, and a next check |
| Traceability | Every run preserves local display time and the UTC run ID |
| Terminology | Every concept has one canonical name and concise definition |
| Reports | Every report artifact links to the observation it supports |
| Extensibility | Every new scenario or method uses one lesson template |
| Human judgment | Every operational decision distinguishes automation from on-call review |
| Validation | Documentation tests cover links, commands, examples, and calculations |

### Alignment score

An overall qualitative score is:

- **Mission and learner intent:** 95% aligned
- **Two-pass teaching behavior:** 85–90% aligned
- **Concept and result traceability:** 85–90% aligned
- **Writing consistency:** 70–75% aligned
- **Documentation discoverability:** 55–65% aligned
- **Maintainer extensibility:** 65–70% aligned
- **Automated documentation validation:** 40–50% aligned

The intent is therefore highly aligned, while the documentation system is not yet as organized or reusable as the educational intent.
