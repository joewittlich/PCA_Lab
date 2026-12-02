# Math practice for PCA

**Type:** Optional worked example
**Prerequisite:** Basic arithmetic and graph reading
**Related lesson:** [Module 1](../README.md)

Allow about 25 minutes. Use paper or a calculator. You will read a small table, draw a pattern, and calculate one score. Start here if you are new to IT or want to review the math before [PCA for a new SRE](pca-method.md).

**The service question:** The CPU is using 0.20 cores. Is that unusual for the traffic we have now? CPU use and request rate often rise together. We need both readings to answer.

## 1. Read the measurements and draw the pattern

The table shows four made-up samples from a healthy service. Each sample contains two measurements from the same time. A CPU reading of 0.20 cores represents 0.20 seconds of CPU time per second.

| Sample | Requests per second | CPU use (cores) |
|---|---:|---:|
| 1 | 8 | 0.16 |
| 2 | 12 | 0.24 |
| 3 | 8 | 0.16 |
| 4 | 12 | 0.24 |

Draw a graph. Put request rate on the horizontal axis and CPU use on the vertical axis. Plot each row as a point. Two points have the same position as earlier points. The healthy points move up and to the right together. This is an example of a positive association.

**Try it.** Where would you plot a sample with 14 requests per second and 0.20 cores? Does it appear to continue the healthy pattern?

Practice plotting with the [Khan Academy scatterplot video](https://www.khanacademy.org/math/statistics-probability/describing-relationships-quantitative-data/introduction-to-scatterplots/v/constructing-scatter-plot) or [OpenStax scatterplot examples](https://openstax.org/books/introductory-statistics-2e/pages/12-2-scatter-plots).

## 2. Find the center and spread

Add the four request rates and divide by four. The mean is `(8 + 12 + 8 + 12) / 4 = 10`. The values are two requests per second below or above that mean.

To get the standard deviation used in this example, subtract the mean from each value, square each difference, take the mean of the squares, and take the square root.

| Calculation | Result for request rate |
|---|---|
| Differences from 10 | −2, 2, −2, 2 |
| Squared differences | 4, 4, 4, 4 |
| Mean of the squares, called variance | 4 |
| Square root of 4, called standard deviation | 2 requests per second |

**Try it.** Find the mean and standard deviation for CPU use.

<details>
<summary>Check the CPU calculation</summary>

The mean is 0.20 cores. The differences are −0.04, 0.04, −0.04, and 0.04. Each square is 0.0016. The square root of 0.0016 is 0.04 cores.

</details>

The lab divides by the number of baseline readings when calculating this variance. Some textbooks also teach a sample formula that divides by one less than that number. Use the calculation above to match the lab's scaling step. Review the [Khan Academy mean video](https://www.khanacademy.org/v/statistics-intro-mean-median-and-mode) and [OpenStax on spread and z-scores](https://openstax.org/books/introductory-statistics-2e/pages/2-7-measures-of-the-spread-of-the-data).

## 3. Put both measurements on the same scale

For each feature, subtract its baseline mean and divide by its baseline standard deviation here. The result tells you how far the reading is above or below the mean in units of standard deviation. A zero means it equals the mean. The lab also sets a minimum scale for features with very small spread. That minimum leaves the numbers in this example unchanged.

| Reading | Standardized request rate | Standardized CPU use |
|---|---|---|
| Healthy row at 8 requests/s and 0.16 cores | `(8 − 10) / 2 = −1` | `(0.16 − 0.20) / 0.04 = −1` |
| Healthy row at 12 requests/s and 0.24 cores | `(12 − 10) / 2 = 1` | `(0.24 − 0.20) / 0.04 = 1` |
| New row at 14 requests/s and 0.20 cores | `(14 − 10) / 2 = 2` | `(0.20 − 0.20) / 0.04 = 0` |

**Try it.** Scale the new row `(14 requests/s, 0.28 cores)` using the same means and scales. Keep the training values when you score new observations.

## 4. Find the closest point and calculate the error

On the standardized graph, the healthy points lie on the diagonal where both coordinates are equal. This is the first principal component in this simple example. PCA keeps that direction. To reconstruct a new point, find the closest point on the diagonal. This is called projection.

For this diagonal, the closest point has the same value on both axes. That value is the average of the two coordinates. For `(2, 0)`, average 2 and 0 to get 1. The closest point is `(1, 1)`. The residuals are `2 − 1 = 1` and `0 − 1 = −1`. The reconstruction error is `1² + (−1)² = 2`.

Check two other points on the diagonal. The squared distance from `(2, 0)` to `(0, 0)` is 4. Its squared distance to `(2, 2)` is also 4. Both are farther away than `(1, 1)`.

**Try it.** What are the closest point and the error for the row with 14 requests per second and 0.28 cores? Suppose the threshold is 1 for this exercise. Which new row would be flagged?

<details>
<summary>Check the projection and decision</summary>

The second new row becomes `(2, 2)`. It already lies on the diagonal, so its closest point is `(2, 2)` and its error is zero. The first new row has error 2, so it crosses the exercise threshold. Both rows have the same new high request rate. Use latency, request success, and capacity to check whether users need help. The exercise threshold is supplied for practice. The lab normally estimates a threshold from its training errors.

</details>

For a deeper explanation of the calculation for other lines, see the [Khan Academy dot product video](https://www.khanacademy.org/math/linear-algebra/vectors-and-spaces/v/vector-dot-product-and-vector-length) and [Khan Academy introduction to projections](https://www.khanacademy.org/v/introduction-to-projections).

## 5. Find each step in the lab

Open the [starter notebook](../../../../notebooks/sre_pca_starter.ipynb). In step 4, find the table of baseline means and scales. In step 5, read the direction weights, called loadings. In step 7, find the reconstruction error and threshold. The notebook uses more features and can keep more than one direction. The idea is the same: adjust for scale, project, and add the squared differences.

In pairs, one person explains why the two new rows have different scores. The other names a check for user impact and one for capacity. On your own, write both answers. Then try the [offline prediction exercise](../../00-first-on-call/en-US/direction.html) and see [how a team could automate these checks](pca-mlops.md).
