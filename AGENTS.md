# PCA Lab guidance for agents

Apply this guidance throughout the repository.

## Purpose

PCA Lab teaches site reliability engineers how to investigate service behavior with principal component analysis (PCA). The learner should be able to explain a result from their own evidence and judge whether PCA helped answer the service question. Assume the learner may be new to IT and comfortable with basic arithmetic and graphs.

## Preserve the learning sequence

1. **Run the lab.** Start the service, generate traffic, and run a scenario.
2. **Observe Grafana.** Compare a healthy period with one change. Record the time and a raw measurement.
3. **Inspect the analysis.** Find that same moment in the PCA report. Write an initial explanation and one question.
4. **Read the how and why.** Follow that question into the method guide. Use a worked example to connect the math to the result.
5. **Return to the same result.** Check the score against the raw measurements, the training period, and the fault timeline. Revise the explanation in your own words.

A learner completes the exercise when they can point to a timestamp, a raw measurement, and one fact about how the score was calculated. They should also be able to say what remains uncertain and what they would check next. A missed flag or a surprising score can support a good explanation.

## Development guidelines

- **Start each change with a learner question.** Identify what the learner will observe, what they might wonder about, and what evidence they can use to answer it.
- **Place explanations where learners need them.** Put a short definition of PCA where it first appears. Link from a report-reading step to the relevant math, and give the learner a clear route back to the same result.
- **Teach PCA and its use in the lab.** Explain how PCA finds directions of variation and how the lab uses reconstruction error to flag unusual combinations. Connect any operational decision to request success, latency, capacity, or other relevant service evidence.
- **Keep results traceable.** Use consistent timestamps, units, run IDs, metric names, and fault labels across Grafana, the notebook, and the reports. Show learners where to verify a claim.
- **Extend the existing lessons in proportion to the question.** Reuse the lab's code, reports, and lesson structure where they fit. Add a scenario or tool when it gives learners a distinct behavior to investigate. Use the same observation and explanation sequence in recorded exercises.
- **Use automation to support repeatable checks.** MLOps examples can show how to record inputs, compare model versions, and monitor score freshness. Make clear where a person reviews evidence and decides how to respond.

## Review a change before submitting it

Walk through the affected lesson as a new learner. Check that you can find a result, ask a question about it, reach the relevant explanation, and return to the same run and time with a better answer. Verify the links, commands, and example calculations you changed. Report which parts you checked with a live run and which you checked with recorded or generated data.
