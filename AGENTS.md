# PCA Lab guidance for agents

Apply this guidance throughout the repository.

## Purpose

PCA Lab teaches site reliability engineers how to investigate service behavior with principal component analysis (PCA). The learner should be able to explain a result from their own evidence and judge whether PCA helped answer the service question. Assume the learner may be new to IT and comfortable with basic arithmetic and graphs.

## Two passes through the same result

Use this approach for live and recorded exercises.

1. **First pass — observe and ask.** Give learners the commands or file links, vocabulary, and units they need to start. In a live exercise, run the scenario and watch Grafana. In a recorded exercise, use the saved measurements and report. Ask learners to record a timestamp and a raw measurement, describe what changed, and offer an initial explanation or question. Make room for “I don’t know yet.”
2. **Offer help when the question arises.** Put links to hints, worked examples, and method explanations next to the question or observation they address. Let learners choose when to open them. Give learners time to observe the result and make their first attempt before revealing an explanation.
3. **Second pass — revisit and explain.** Return learners to the same run, time window, and measurements. Ask what they would revise in their first explanation, which evidence supports the revised answer, what the PCA score adds, and what remains uncertain. Ask what they would check next.

A learner completes the exercise when they can support an explanation with a timestamp, a raw measurement, and one fact about how the score was calculated. A missed flag or a surprising score can support a good explanation.

## Development guidelines

- **Start each change with a learner question.** Identify what the learner will observe, what they might wonder about, and what evidence they can use to answer it.
- **Make the two passes easy to follow.** Define PCA briefly where it first appears. Use short instructions and label the report views and controls the learner needs. Link from a report-reading step to the relevant math and back to the observation.
- **Teach PCA and its use in the lab.** Explain how PCA finds directions of variation and how the lab uses reconstruction error to flag unusual combinations. Connect any operational decision to request success, latency, capacity, or other relevant service evidence.
- **Keep results traceable.** The clock a learner reads is the local time on the computer running the lab: Grafana, the scenario lines, the analyze output, and the notebook. Run ids stay the UTC id the scenario prints, and saved JSON keeps that same instant, so an old run still opens. Use the same units, metric names, and fault labels across Grafana, the notebook, and the reports. Show learners where to verify a claim.
- **Extend the existing lessons in proportion to the question.** Reuse the lab's code, reports, and lesson structure where they fit. Add a scenario or tool when it gives learners a distinct behavior to investigate.
- **Use automation to support repeatable checks.** MLOps examples can show how to record inputs, compare model versions, and monitor score freshness. Make clear where a person reviews evidence and decides how to respond.

## Review a change before submitting it

Every new scenario should identify the question its added complexity lets a learner investigate. Every new explanation should identify the observation it helps the learner revisit.

Walk through both passes of the affected exercise as a new learner. Check that you can make a first observation, choose when to use help, and return to the same run, time window, and measurements to revise your explanation. Verify the links, commands, and example calculations you changed. Report which parts you checked with a live run and which you checked with recorded or generated data.
