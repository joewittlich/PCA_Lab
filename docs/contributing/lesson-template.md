# Live lesson template

Before drafting, read [HTML and Markdown ownership](html-markdown-ownership.md).

Use this template for a new or revised live lesson. Keep the two-pass learning sequence, but remove detail that is not needed for the learner's question.

## Required sections

### 1. The question

Name the service behavior or operational question the learner will investigate.

It should be observable and should not be phrased only as "learn PCA."

### 2. Run card

Include:

- Stack
- Dashboard
- Load command
- Scenario profile
- Feature set
- Analysis command
- Report directory
- Stop commands
- Expected duration

Link setup details to the [live prerequisites](../start/live-prerequisites.md) and commands to the [command reference](../reference/commands.md).

### 3. Before you start

List only prerequisites specific to this lesson:

- Stack dependency
- Load script
- Terminal count
- Environment variables
- Earlier module if required

### 4. Run the scenario

Present the timeline by chapter or phase.

For each chapter, identify:

- Clock
- Duration
- Fault or regime state
- Raw measurement to observe
- Unit
- Learner question

Do not reveal a recorded result in this section.

### 5. First pass: observe and ask

Ask the learner to record:

- UTC run ID
- Local timestamp
- Raw measurement
- Unit
- Initial explanation or question

Allow "I don't know yet."

### 6. Choose help

Put hints beside the question they answer.

Use details or links for:

- Method guidance
- Math examples
- Chapter or fault behavior
- Report field meaning

Do not reveal a recorded result as a prediction.

### 7. Second pass: revisit and explain

Ask the learner to return to:

- The same run
- The same timestamp or chapter
- The same raw measurement

They should revise their explanation and identify:

- Supporting evidence
- What the score adds
- What remains uncertain
- The next check

### 8. When you are done

Use measurable completion evidence:

- Timestamp
- Raw measurement
- Unit
- One fact about the model or score calculation
- One uncertainty
- One next check

### 9. Stop and clean up

State whether to:

- Stop load only
- Stop the stack
- Preserve reports
- Delete volumes

### 10. Recorded example

Keep recorded examples behind the second-pass section or inside a details block.

Say clearly:

- The example is one run
- Its values are not a prediction for every run
- The learner should open it only after making a first-pass attempt

## Two-pass review

Before a lesson is complete, verify:

- The learner can observe a result before reading help.
- The hint answers the question it appears beside.
- The second pass uses the same evidence as the first pass.
- Local time and UTC run IDs are not confused.
- Units and metric names match Grafana, the scenario, and reports.
- The result is an evidence starting point, not a root-cause claim.
- Commands and report paths work on the documented platform.
