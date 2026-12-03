# Choose an experience

Choose the lowest-friction experience that answers the question you want to investigate.

The learner completion rule is the same throughout the lab: support an explanation with a timestamp, a raw measurement and unit, and one fact about how the score was calculated.

| Experience | Time | Docker | Your first question | Recommended for |
|---|---:|:---:|---|---|
| [First on-call exercise](../modules/00-first-on-call/en-US/index.html) | About 15 minutes | No | Which evidence supports a handoff? | Your first visit or a browser-only session |
| [Synthetic PCA analysis](quickstart.md#try-pca-without-docker) | 5–10 minutes | No | What does reconstruction error look like in generated data? | Quick setup of the code and reports |
| [Module 1, lesson 1](../modules/01-one-service/lesson-1-single-faults.md) | About 40 minutes | Yes | How do latency, CPU, and errors appear in one service? | The first live experiment |
| [Module 1, lesson 2](../modules/01-one-service/lesson-2-combined.md) | About 3 hours | Yes | How do retries, timeouts, and a lingering memory change interact? | A longer recorded or live result |
| [Module 2](../modules/02-dependencies/README.md) | 36–95 minutes per lesson | Yes | Which dependency or client view best explains a failure? | Dependency analysis |
| [Module 3](../modules/03-regimes/README.md) | 70–100 minutes per lesson | Yes | Is busyness normal for this traffic, repeated job, or operating level? | Healthy regimes and seasonality |
| [Module 4](../modules/04-morning/README.md) | 45–100 minutes per lesson | Yes | Which pipeline hop explains a user-facing symptom? | Multi-service investigations |
| [Build reusable lesson datasets](quickstart.md#build-a-saved-dataset-batch) | About 100 minutes for the compressed preset | Yes | Which scenarios should a facilitator capture once for later learners? | Repeat workshops or multiple learners |

Learners do not need to generate a new run for every live lesson. A facilitator can run
`sre-build-datasets` once, retain the Prometheus volume and manifests, and distribute the saved run
IDs. Use sequential mode on a normal laptop, or isolated parallel mode when the host has enough
CPU, RAM, and available ports.

## Recommended path

Start with the [first on-call exercise](../modules/00-first-on-call/en-US/index.html) if:

- You cannot start Docker.
- You have about 15 minutes.
- You want to practice reading evidence rather than operating a stack.

Start with [Module 1, lesson 1](../modules/01-one-service/lesson-1-single-faults.md) if:

- Docker is already running or you can complete [live prerequisites](live-prerequisites.md).
- You want to compare Grafana with PCA reports.
- You want a complete live scenario.

Start with [synthetic analysis](quickstart.md#try-pca-without-docker) if:

- You want to validate the Python installation.
- You do not need live service behavior yet.
- You want to inspect the notebook and report fields.

## After you choose

Keep this evidence for both live and recorded exercises:

- The run ID
- A local timestamp
- One raw measurement
- Its unit
- One initial explanation or question
- The report or Grafana view you used

Then choose help only when it answers your question. Return to the same run and measurement for the second pass.
