# Buddy note: the archetype boundary, and new data on an old PCA space

From dmcoins22, transcribed from the chat screenshot. Wording, breaks, and typos are his. The four blocks were separate bubbles.

## Original text

The best thing with that archetype analysis boundary is once you have the boundary that is now your rules (as long as you have put all pre existing data in). So like I mentioned before you can test anomalies that are new that deviate outside older convention (and then discover exactly how and what caused them specifically to go outside the border), and then the cooler thing that I have been using it for mostly is testing and validating the diversity one offers in whatever they specialize especially in a market sense.

For me I use it for chemical diversity so for example say a company wants to make chemical compound libraries for protein targets, you don't need to know anything about chemistry to know there are lots of combinations of elements and "sequences" of elements one could generate. When a company tests their library and maps it on this space they can see whether they have low diversity or high diversity. You might want to make low diversity for specific screen or targets vs

Other screens that are more diverse for plenty of targets, etc.

The nice part about PCA is that if you ever get new data you can transform it on the same space by using the coefficients you got from your original analysis

However using archetype analysis on added new data does pose challenges and that's why depending on the data sometimes you might want to redo the PCA wi the archetypal analysis. It gets a little complex in those cases. General speaking of it's like one data point you can generally map it onto the pre existing space fine, but the problem with bulk new data is that it in itself will shift the archetypes and even the PCA scores by introducing more data

## How this applies to our experiments

The earlier scribble, `possible_future_module_partti-archetypal-analysis-explanation.md`, is the method primer. This note is about the runs we already have. We have not fit archetypes on any of them.

His precondition is the whole lesson. The boundary is a set of rules only when it was built from the older convention. A boundary built from the new regime will call that regime normal, and the only "anomalies" left are the points that are weird even inside the new regime.

That is what the chaos hour did.

Run `20261201T162023Z`, seed `4cc03a9e4fbedd4b`, armed 10:26–11:26 local. The sidecar recorded a 5xx in 238 of 241 bins, a 404 in 229, and a 401 in 85. No bin was quiet. Both fits used `first_fraction`, the first 40% of the cleaned window, rather than a manifest baseline that stops at the arm. The morning-user training window runs 10:19–10:46, so about 20 minutes of armed traffic is inside the rules. The morning fit dropped the healthy prefix while cleaning, starts at 10:25, and trains through 10:49, almost all of it armed.

The coefficients learned that drizzle. Morning-user kept k=4, explained 95.9%, and set the threshold at 1.337. Morning kept k=7, explained 90.3%, and set the threshold at 4.006. On the PC1–PC2 scatter the training points and the later points sit in the same cloud. The chaos chapter flagged 20 of 240 samples on the user fit and 16 of 240 on the morning fit. The judge then marked about 220 of 241 bins a miss: the caller was hurt, and the point was still inside the space those coefficients call normal. The flags that did fire are the spikes that leave the drizzle, mostly the 401 bursts. That is his "deviate outside older convention" with the convention already replaced by the new data.

The lab's ordinary path is the PCA sentence he likes. `fit_pca` stores the baseline mean, the floored scale, the loadings, k, and the threshold. `score` and the exporter apply those frozen coefficients to later rows. One new 15-second sample does not move the space. Module 1 and module 2 get this split almost for free, because the manifest baseline ends before the first fault or regime and the chapter is scored after. Chaos had no `baseline_end`, so the bulk of the new regime was inside the fit. Refitting the same window, which section 5 of `notebooks/module4_chaos_run.ipynb` does, reproduces those coefficients. It does not recover a boundary around the quiet prefix.

His warning about bulk data is the difference between those two operations. Mapping one new bin with a frozen `W` leaves the scores of the old bins alone. Putting the armed hour into the fit moves `W`, moves every PC score, and moves the threshold. The quiet prefix cannot even compete in the morning fit: coverage dropped it before `choose_baseline` ran, so there was no older convention left to be the rules.

"Discover exactly how and what caused them to go outside" is the step these runs do not complete. The fit names the series farthest from the kept space. The judge then asks whether that name can cause the caller status in the sidecar. On the user fit, 10 flags named a real 404 or 5xx and 10 named a series that was still under the floor, nine of them `checkout_cpu`. On the morning fit, 11 flags named a real caller symptom or a real auth refresh, and 4 named a series that does not explain that bin (`user_req_rate` twice, plus one auth name and one 401 name on bins with no 401). The mechanisms on almost every bin were the read-deadlock and the cursor. `store_lock_wait` is flat in the raw rows, so it becomes its own leftover component (PC15, loading 1 on that series and about 0 elsewhere) and is left out of the reconstruction. The sidecar knows the cause. The Prometheus series the coefficients can see does not move, so distance-from-the-space cannot say "the lock." An archetype breach would have the same second problem. Outside the polytope would be a clean fact. Which hop produced the breach would still be a separate argument, which is the hard limit already written in the PartTI scribble.

The diversity use is a different question, and it fits the entropy library better than it fits the reconstruction score. He maps a designed collection into a fixed space and reads whether it fills that space or sits in one corner. The chaos profile is a library of draws: deadlock, cursor, auth, files, disk, pool, poison, throttle. This seed occupied two corners. Deadlock and cursor fired in nearly every bin. Auth fired in bursts. Files showed up in 3 bins. Pool, disk, and 429s never crossed the judge's bars. A diversity reading of this hour is "specialized," the low-diversity screen in his chemical example. The reconstruction score answered a different question and mostly said "this looks like the rest of the armed hour."

The two feature sets are a small version of the same map. Morning-user is nine caller and CPU series. PC1 carries 56% and is the shared level of rate, errors, latency, in-flight, and CPU. PC3 is almost pure `user_401_ratio` (loading 0.97). Adding the hop series does not add a new occupied corner for the lock or the disk. It spreads the same caller movement, drops PC1 to 33%, and spends the extra components on series that barely vary. Wanting a low-diversity screen (one fault, as in the module 1 chapters) or a high-diversity screen (many mechanisms at once) is a property of which draws fire, not of how many descriptors the fit is handed.

What a later experiment would have to hold still, if we ever test his boundary on this stack:

- Fit the rules only on rows from before the arm, or before the first fault. Do not use `first_fraction` on a window whose first 40% is already the new regime.
- Freeze those coefficients, or that polytope, and project the chapter through them. One bin at a time is the operation he says is safe.
- A refit that includes the chapter is a different experiment. It answers "what does the space look like once the new bulk is allowed to move it," which is the refit section 5 already shows.
- Score diversity on the sidecar draws and on the PC loadings of a frozen quiet baseline. The chaos judge remains the check on whether a named series explains the caller. Crossing a boundary does not, by itself, name the hop.

No PartTI fit belongs in the current module. The chaos lesson already contains the result his precondition predicts.
