# Explanation of PartTI (Pareto Task Inference) and Archetypal Analysis

Your friend is pointing you at a different geometric approach to multivariate data than the PCA reconstruction-error method you’re using in PCA_Lab.

## What he means by archetypal analysis + PartTI

**Archetypal analysis** (Cutler & Breiman, 1994) represents every observation as a **convex combination** (i.e., a weighted average that sums to 1) of a small number of extreme points called **archetypes**. Those archetypes are forced to lie on the boundary of the convex hull of the data. Geometrically you end up with a polytope (a polyhedron in higher dimensions) whose vertices are the archetypes. Everything inside the polytope can be expressed as a mixture of those extremes; anything outside cannot.

**PartTI / ParTIpy** (Pareto Task Inference, now available as the Python package `partipy` at [partipy.readthedocs.io](https://partipy.readthedocs.io)) is a modern, scalable implementation of this idea that was developed for single-cell biology. In that domain the archetypes are interpreted as pure “task specialists” (e.g., a cell optimized for glycolysis vs. one optimized for gluconeogenesis). The faces of the polytope represent the Pareto trade-offs: you can’t improve one task without sacrificing another. Interior points are generalists that balance multiple tasks. The code is relatively straightforward once you have the data in the right format, which is why he said the scripts are easy to understand and that you can adapt it with Claude/ChatGPT for non-biological data.

## What he means by “gives a shape and boundary” and the hard-limit problem

When you fit the archetypes on historical data, you obtain a concrete polyhedral boundary. Any new observation can be checked against that boundary:

- Inside or on the boundary → it is a plausible mixture of the known extremes.
- Outside → it cannot be expressed as a convex combination of the archetypes you learned. Something qualitatively new has appeared.

That is the “hard limit” he is stuck on. Crossing the boundary is an unambiguous geometric fact, but explaining *why* it happened is often not. In biology you can sometimes map the archetypes back to known gene programs or pathways and get a quantitative story. In other domains (or when the breach is subtle) you may only get a list of candidate explanations that you have to reason about abstractly. That is exactly the tension he describes: the method gives you a clear, objective “this point is outside the historical shape,” but turning that fact into a causal or operational explanation can become abstract and non-unique.

## How this relates to what you’re doing

PCA (what PCA_Lab does) finds the *subspace* that best reconstructs the data and scores anomalies by reconstruction error. Archetypal analysis / PartTI finds the *convex hull extremes* and scores anomalies by whether a point lies outside the polytope. Both are unsupervised geometric methods, but they emphasize different structures:

- PCA is sensitive to variance and correlations inside the cloud.
- Archetypal analysis is sensitive to the shape of the boundary and to trade-offs between extremes.

For SRE metrics (request rate, error ratio, latency quantiles, saturation, etc.) the PartTI-style view could be interesting if your “normal” operating points tend to lie on a low-dimensional polytope of trade-offs (e.g., high throughput vs. low latency vs. low error rate). A point that suddenly appears outside that polytope would be a strong signal that the system has entered a regime that cannot be described as a mixture of previously observed behaviors—precisely the kind of “hard limit” your friend is wrestling with.

In short: he is recommending a method that turns the historical cloud of points into an explicit polyhedral envelope and then asks whether new data stay inside that envelope. The geometric detection is clean; the interpretation of a breach is often where the work (and the abstraction) begins.

---

*Sources: partipy documentation (https://partipy.readthedocs.io), ParTI original work, and archetypal analysis literature (Cutler & Breiman 1994).*
