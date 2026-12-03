# PCA Lab documentation

PCA Lab teaches SRE investigation with live service measurements, PCA, reconstruction error, and recorded evidence.

## Choose how to start

Open the [HTML documentation landing page](index.html) for a browser-first course map.

| Your goal | Start here |
|---|---|
| Practice a first on-call handoff without Docker | [Module 0: first on-call exercise](modules/00-first-on-call/en-US/index.html) |
| Run a short, live investigation | [Live quick start](start/quickstart.md) |
| Explain the first live result | [PCA for a new SRE](modules/01-one-service/en-US/pca-method.md) |
| Understand the reports | [Report anatomy](reports/report-anatomy.md) |
| Learn the lab's terminology | [Glossary](concepts/glossary.md) |
| Understand the infrastructure | [Technology stack](technology-stack/README.md) |
| Walk through Module 1 as a learner or facilitator | [Module 1 learner walkthrough](start/learner-walkthrough.md) |
| Find a command or recover from an error | [Command reference](reference/commands.md) and [Troubleshooting](reference/troubleshooting.md) |

If you are not sure which experience fits, use [Choose an experience](start/choose-an-experience.md).

Live data is a prerequisite, not a per-learner requirement. The
[dataset builder](start/quickstart.md#build-a-saved-dataset-batch) can generate one shared set of
manifests and reports. Learners can reopen the saved UTC run IDs without rerunning each lesson.
Use sequential mode on a normal laptop, or isolated parallel mode with remote-write or federation
when the machine has enough CPU, RAM, and available ports.

## The learning sequence

The two-pass pattern is the same for live and recorded exercises:

1. **Observe and ask.** Record a timestamp, raw measurement, units, and an initial explanation or question.
2. **Choose help.** Open a hint or method guide only when it answers the question you are investigating.
3. **Revisit and explain.** Return to the same run, timestamp, and measurement. Explain what evidence supports a revised answer, what remains uncertain, and what to check next.

A missed flag or surprising score can still support a useful explanation.

## Live lessons

| Module | Question | Lessons |
|---|---|---|
| [Module 0: first on-call](modules/00-first-on-call/README.md) | How can a responder explain a service slowdown from recorded evidence? | [First on-call handoff](modules/00-first-on-call/en-US/index.html), [Prediction exercises](modules/00-first-on-call/en-US/prediction-exercises.md) |
| [Module 1: one service](modules/01-one-service/README.md) | How do known faults appear in one service? | [Single faults](modules/01-one-service/lesson-1-single-faults.md), [Combined faults](modules/01-one-service/lesson-2-combined.md) |
| [Module 2: dependencies](modules/02-dependencies/README.md) | Where does a dependency failure appear? | [Where it sits](modules/02-dependencies/lesson-1-where-it-sits.md), [Wave and breaker](modules/02-dependencies/lesson-2-wave-and-breaker.md) |
| [Module 3: regimes](modules/03-regimes/README.md) | When is a healthy operating level incident-like? | [Busy day](modules/03-regimes/lesson-1-busy-day.md), [The job](modules/03-regimes/lesson-2-the-job.md) |
| [Module 4: the morning](modules/04-morning/README.md) | How do user-facing symptoms move across a pipeline? | [The job](modules/04-morning/lesson-1-the-job.md), [Three hops](modules/04-morning/lesson-2-three-hops.md), [Overlapping morning](modules/04-morning/lesson-3-overlapping-morning.md), [Sort chaos](modules/04-morning/lesson-4-sort-chaos.md) |
| [Module 5: frozen boundaries](modules/05-boundaries/README.md) | How do frozen, refit, and archetype boundaries respond to new behavior? | [Frozen boundary](modules/05-boundaries/lesson-1-frozen-boundary.md), [Archetypes and diversity](modules/05-boundaries/lesson-2-archetypes-diversity.md), [Traffic profiles](modules/05-boundaries/lesson-3-traffic-profiles.md) |

Browser lesson sites:

- [Module 0: first on-call](modules/00-first-on-call/en-US/index.html)
- [Module 1: one service](modules/01-one-service/index.html)
- [Module 2: dependencies](modules/02-dependencies/index.html)
- [Module 3: regimes](modules/03-regimes/index.html)
- [Module 4: the morning](modules/04-morning/index.html)
- [Module 5: frozen boundaries](modules/05-boundaries/index.html)

Each live module has a browser lesson site that follows the two-pass learning pattern:

- [Module 1 HTML site](modules/01-one-service/index.html)
- [Module 2 HTML site](modules/02-dependencies/index.html)
- [Module 3 HTML site](modules/03-regimes/index.html)
- [Module 4 HTML site](modules/04-morning/index.html)
- [Module 5 HTML site](modules/05-boundaries/index.html)

Module 1 is the recommended first live module. The recorded first-on-call exercise is the lowest-barrier starting option.

## Concept guides

- [PCA for a new SRE](modules/01-one-service/en-US/pca-method.md)
- [Math practice for PCA](modules/01-one-service/en-US/pca-math.md)
- [PCA experiment to an on-call tool](modules/01-one-service/en-US/pca-mlops.md)
- [Glossary](concepts/glossary.md)

## Reference

- [Live prerequisites](start/live-prerequisites.md)
- [Command reference](reference/commands.md)
- [Troubleshooting](reference/troubleshooting.md)
- [Analysis package guide](../src/sre_pca/README.md)
- [Repository README](../README.md)

## Contributing

- [HTML and Markdown ownership](contributing/html-markdown-ownership.md)

- [Live lesson template](contributing/lesson-template.md)
