# Module 4 bonus lesson: how do we sort chaos

| | |
|---|---|
| Author | (placeholder) |
| Date | 2026-11-30 |
| Status | Draft |
| Branch | `module4` (cut from `main` at `696e7e0`, uncommitted, not merged to `main`) |
| Profile | `morning-chaos` |
| Lesson | `docs/modules/04-morning/lesson-4-sort-chaos.md` |

## Overview

Lessons 1–3 turn morning faults on and off with a clock. `Chapter.faults`, `Chapter.pulses`, and `morning_open_chapters` post one rate or boolean for a whole stretch: deadlock at 0.25, files errors at 1, an auth pulse from minute 18 to 20. The reconstruction-error fit then has a rectangle to line up with. This bonus lesson removes the rectangle.

Armed attempts at queue, worker, store, files, and auth each consume a fresh 64-bit word from a seed the operating system supplies once per live run. Batch, catalog, checkout, and sync do not draw a failure coin of their own. The producer keeps `BATCH_INTERVAL_S` at 0.05, which is the existing job clock, not a fault rectangle. The pipeline regime stays on for the whole run and is logged as `hold`, not `ON`. No fault `ON` event is written, so `choose_baseline` uses `first_fraction` on the Prometheus window. That window includes a healthy prefix (the two-minute pad, plus whatever ran between load start and arm). The judge scores a bin when `t + 15 s > armed_at` and `t < scenario.end`, so the epoch bucket labeled up to 15 s before arm is kept. A bucket that ends at or before `armed_at` is not judged. After the run, a harness compares the existing `morning-user` and `morning` fits to a 15-second ground-truth sidecar those fits are not allowed to see. The question is whether `top_contributor` names a mechanism that was actually capable of catalog or checkout impact in that bin. The lesson does not retune `k`, the threshold, the feature set, or the batch interval to make that comparison come out well.

The realization of a live run is the sidecar, not a resimulation. The engine is deterministic given `(seed, stream, n)`, which is what an offline test replays. Two unseeded live runs do not share a seed, and even a pinned seed does not reproduce Prometheus, because k6 path choice and thread timing are not the engine.

## Background & Motivation

### What the finished lessons already showed

These numbers are recorded evidence, not a promise about the chaos run. Do not rerun the lessons to refresh them, and do not put them on the bonus page.

Lesson 1, run `20261201T001329Z`, profile `morning`. User fit `reports/module4-morning-user` (manifest baseline, k=2, 96.9 percent): healthy batch 59/60 named `user_lat_p95` (about 5 ms to about 46 ms, errors at 0); stuck 40/40 named `user_404_ratio` on 39. Job fit `reports/module4-morning-job` (`--train-chapters batch`, k=3, 90.7 percent): batch 1/60; stuck 40/40 named `checkout_cpu` on 30 while checkout CPU stayed about 0.009 cores. Stuck raw: 404 ratio about 0.29, queue depth mean about 5900, DLQ 0, 5xx 0.

Lesson 2, run `20261201T022713Z`, profile `morning-hops`. Deadlock: user 5xx about 0.33, lock wait about 0.28 s, sync error 0, depth mean about 3000. Files: sync error about 0.95, user 5xx about 0.19, lock wait at the floor. Auth: user 401 about 0.94, refresh failures about 21/s, `sync_lat_p95` coverage 0.12 so the wider fit kept 12 of 32 auth rows, all named `auth_refresh_failures`. The user fit names both 5xx hops `user_5xx_ratio`. The wider fit names files and the token, and names lock wait on 2 of 32 deadlock rows.

The methodology under test already fails in known ways:

- It names a user status code more reliably than the hop.
- `score` sets `top_contributor` to the largest squared residual, so a flat series can win when a large raw move was absorbed by a kept component.
- `preprocess` drops a column whose not-null fraction is below 0.8 and then `dropna(how="any")`, so a hole removes rows. Those rows are not a pass.
- `queue_depth` rises both when the worker stops acking and when deadlock merely slows it.
- `store_pool_wait` did not move (about 0.95 ms) at the lesson 2 deadlock rate.

Lesson 3 (`morning-open`) is a 40-minute overlap of posted rates plus one auth pulse. It is still a timetable. This bonus does not replace it.

### Why a clock cannot host this lesson

`runs.record_event` sets `scenario.baseline_end` on the first event that starts with `fault ` or `regime ` and ends with ` ON`. `choose_baseline` then prefers, in order, a chapter mask, `--baseline-minutes`, `[baseline_start, baseline_end - 2 min)`, rows before the first demo-app fault gauge, and finally the first 40 percent. Morning fault gauges are not in that frame: `prom.FAULT_QUERY` is `demo_fault_active` on `job="demo-app"` only. The Morning board's overlay, `max by (type) (morning_fault_active)`, is dashboard-only.

A chaos run that emits `fault deadlock=0.25 ON` is lesson 3 again. A chaos run that emits nothing leaves `baseline_end` unset, the manifest bound is `None`, and the fitter uses `first_fraction`. That is the rule this lesson keeps.

### What is already per attempt, and what is not

Several services already flip a coin, but the coin's probability is a process-wide field set from the scenario:

| Call | Where | Today |
|---|---|---|
| Queue publish | `queue.publish` | one `random.random()` against `throttle_rate`; 429 |
| Worker deliver | `worker._once` | `poison_rate`, or `ack_on is False` which skips `/next` entirely |
| Store `/read`, `/write` | `store._in_slot(True)` | `deadlock_rate`; on a hit, sleep `LOCK_HOLD_S` (0.30 s) and HTTP 500 |
| Store `/changes`, `/latest` | `store._in_slot(False)` | deadlock forced off; disk delay still applies |
| Disk | same function | sleep `disk_used * DISK_S_AT_FULL` (`DISK_S_AT_FULL` is 0.15 s) on every slot, not a coin |
| Files read and upsert | `files._maybe_fail` | one roll, precedence 500 then 429 then 404 |
| Auth issue and refresh | `auth._mint` | boolean `refresh_fail`, not a rate; both routes 401 |
| Batch publish, worker write, sync upsert, checkout files read | callers | two extra attempts (3 total) on 429 and 5xx |
| Catalog `/api/latest` | `catalog.latest` | two extra store reads, 25 ms apart, on 404 only |

`load/load-morning.js` is constant-arrival, timeout 10 s, no thresholds: about 50 percent `GET /api/item?id=hot-1`, 30 percent `GET /api/latest`, 20 percent `GET /api/checkout?id=hot-1`. It does not call demo-app. `--features app` on a morning run scores the idle demo app. This lesson must not do that.

User RED is catalog and checkout only. Hot keys `hot-1`..`hot-32` are seeded in both store and files, so a quiet checkout of `hot-1` does not need sync. Sync advances its cursor only after upsert HTTP 200 and does not skip a failing row. A failed refresh is not a sync upsert error (`sync._loop` sleeps 0.5 s and continues). Deadlock does not hold `/changes`, which is why lesson 2 saw sync error stay at 0 while user 5xx rose.

Retries absorb a 429 that a later attempt does not repeat. Files 404 is not retried (`checkout._files_read` retries only 429, 500, 502, 503). Checkout turns a files 500 into user 502. Catalog turns a store 500 into user 500 and a store 404 on `/api/latest` into user 404. Queue dead-letter is `attempts > MAX_ATTEMPTS` with `MAX_ATTEMPTS = 2`: the third nack increments `queue_dlq_total`. Stuck ack never nacks, so DLQ stays at 0 while depth rises. Poison nacks without writing. The cursor (`batch.last_id`) advances on successful publish, not on write, so a key the worker has not written is a catalog 404 after the 50 ms retry window.

None of that menu requires a new service, broker, or datastore. It does require the draw to move off the process-wide field.

## Goals & Non-Goals

### Goals

- One new profile, `morning-chaos`, and one new lesson page. Sixty minutes of scenario, ninety minutes of load, constant 20 rps, `BATCH_INTERVAL_S` left at 0.05 (about 20 messages/s).
- A new word on each armed publish attempt, worker loop, store slot, files attempt, and auth cycle, from a seed taken with `os.urandom` and stored on the run manifest. Not a word on every user request, and not a sticky `ack_on=False`.
- A 15-second sidecar the PCA feature sets do not include, and a harness that judges the existing `morning-user` and `morning` scores against it.
- Offline tests of the engine and the judge with a pinned seed and a synthetic scores frame. No Docker, no Prometheus, no asserted live contributor name.
- Lessons 1–3, module 1, and the frozen files listed under Out of scope keep their current behavior when entropy is not armed.

### Non-goals

- Implementing this design in the same change as the document, running the chaos profile, committing, pushing, or merging `module4` to `main`.
- Changing `choose_baseline`, the `ON` event rule, `k`, `--quantile`, `--var-target`, `DEFAULT_QUERIES`, `--features app`, or `--features dependencies`.
- Adding ground-truth labels, or any new series, to `MORNING_USER_QUERIES` or `MORNING_HOP_QUERIES`. A files-read error series would make the files-versus-deadlock question easier. That gap stays.
- A second Grafana dashboard, a Grafana restart, or a Grafana password reset. The board `sre-pca-lab-morning` (uid `sre-pca-lab-morning`) is the board.
- Changing `load/load-morning.js`, `load/load.js`, `load/load-day.js`, the exporter, synthetic data, the benchmark, `prometheus.yml`, `prometheus.dependencies.yml`, `services/db`, `services/external`, or `app/main.py`.
- Pulling module 1 faults (`latency`, `cpu`, `errors`, `leak`, `db_scan`, `breaker`) into this lesson.
- Retuning the batch burn, the stuck-ack behavior of lessons 1–3, or lesson 3's posted rates.
- Archetypal analysis, per-pod or remote Prometheus, detector shopping, or folding `docs/first-on-call/` into the module.
- A notebook scorer. The empty-`RUN_ID` notebook path stays the original 11 descriptors.
- Making two live runs with the same seed emit the same Prometheus matrix. The seed fixes the engine, not the arrival process.

## Proposed Design

### Profile and clock

```python
MORNING_CHAOS_LOAD = "90m"

def morning_chaos_chapters() -> list[Chapter]:
    """60 minutes: the pipeline is held. Armed attempts draw. No fault rectangle."""
    return [
        Chapter("chaos", 60, "unlabeled", regimes=PIPELINE, regime_hold=True),
    ]
```

`PIPELINE` is the existing `(("pipeline", "on"),)`. The chapter has empty `faults`, empty `pulses`, no `ramp`, and no `wave`. Role `unlabeled` does not log `baseline start`. `regime_hold=True` logs `regime pipeline=on hold`, which `record_event` does not treat as an opening.

`_play_chapter` cannot host this. It always applies `chapter.faults` and would have no seed step between `set_fault("reset")` and the pipeline. A dedicated `_run_chaos` calls the same helpers (`_remember_plan`, `_start_chapter`, `_end_chapter`, `set_fault`, `runs.record_event`) and does not go through `_play_pulses`. `_run_default` and `_run_long` stay untouched. `run_scenario` gains one branch next to `morning-open`.

Exact events, in order:

1. `chapter chaos start`
2. `entropy seed=<16 hex chars> armed`
3. `regime pipeline=on hold`
4. `regime pipeline OFF`
5. `chapter chaos end`
6. `scenario done`

No event starts with `fault `. The entropy line does not end in ` ON`. `scenario.baseline_end` stays JSON `null`. Ctrl+C uses the same cleanup as `_run_named`: close the open chapter, `set_fault("reset")` (which disarms), log `interrupted - faults reset`.

Load is `load-bg 90m 20` with `LOAD_SCRIPT=/scripts/load-morning.js`, started, then the scenario as soon as that command returns. The page tells the reader not to insert a wait. The harness prints `scenario.start - load.start`. If that gap exceeds 2 minutes it prints a one-line warning and still judges. It does not rewrite the mask and it does not hard-fail: a hard fail at 2 minutes would not remove the healthy rows that are already inside a shorter gap, and the operator cannot make the pad zero. The warning is so a long accidental quiet stretch is visible in the log.

At 20 user rps and 20 pipeline messages/s for 60 minutes the run is about 72,000 user requests and 72,000 publish attempts, plus retries. The sidecar is about 240 closed bins and well under 1 MB. Per-request logs are not written.

### Baseline, and what that does to the test

`cli.main` calls `runs.baseline_bounds`. That returns `None` when `baseline_end` is missing, so `choose_baseline` never takes the manifest branch. `FAULT_QUERY` stays empty of morning types, so the first-fault branch does not see this lesson either. The lesson commands do not pass `--baseline-minutes` or `--train-chapters`. With those inputs the rule is `first_fraction`.

The training rows are not "the first 40 percent of the scenario." `query_window` is `[load.start - PAD, scenario.end + PAD]` with `PAD` = 2 minutes, and `choose_baseline` then takes the first `max(20, int(len(df) * 0.4))` rows of whatever survived `preprocess`. There are no demo-app fault rows to strip. `fit_pca` still sets the threshold to the 0.99 quantile of reconstruction error on that mask (`threshold_quantile` default 0.99, `var_target` default 0.90). Nothing in this lesson passes `--k` or `--quantile`.

That window always contains a healthy prefix. Its length is the 2-minute pad, plus `scenario.start - load.start`, plus the seconds between `chapter chaos start` and a successful arm. Until arm, the load is ordinary morning traffic: seeded `hot-1`, tokens refreshing on the existing TTL, pipeline still off. Prometheus samples in the pad are in the frame when they exist. Entropy is armed before `pipeline` is turned on, so the first armed attempt does draw inside the training window, but the rows before arm do not. Calling this "no healthy opening" would be false. A separate healthy chapter with draws off, then draws on, is still rejected: that is a clock, and the first `fault … ON` or `regime … ON` would set `baseline_end`.

The judge scores a bin when its 15-second interval overlaps the armed window: `t + 15 s > armed_at` and `t < scenario.end`. The label stays the epoch floor. The first armed bucket can therefore have `t` up to 15 s before `armed_at`, and it is still judged, because services record nothing while disarmed. A bucket that ends at or before `armed_at` is not judged. The fit may still have trained on the healthy prefix. That is the test: reconstruction error is relative to a mask that mixes healthy rows with chaos, and the harness does not pretend the mask was pure chaos.

Consequence: a symptom that is common in those training rows is typical, not anomalous. Steady user 5xx at a few percent will mostly not flag. A burst that is rare inside the training window still can. The harness counts misses. A miss is a result. It is not a reason to change the fitter, to drop the prefix by hand, or to emit a dummy `ON`.

`baseline_bounds` starts at `load.start` (or `scenario.start` when there is no load block), not at the `ON` stamp. An `ON` event would train on `[load.start, ON - 2 min)`. That mask stays `manifest` once the interval contains 20 samples, and falls through to `first_fraction` only when `mask.sum() < 20`. The step is 15 s, so 20 samples are 300 s. Added to the 2-minute margin, the load lead-in that fills the mask is about 7 minutes before the `ON` stamp, not about 2. A lead-in of about 6 minutes still falls through. An 8-minute lead-in stays `manifest` and trains on the healthy load. `preprocess` dropping the `rate()[1m]` warmup makes the required lead-in longer, because those rows are already gone before the count. This lesson does not emit that event. The earlier draft's claim that "an ON at the first second always falls through" was wrong once the lead-in already held 20 samples.

`preprocess` can also delete rows (`ffill`/`bfill` limit 4, then `dropna(how="any")`). A sidecar bin with no scored row is `lost_impact` or `lost_quiet`. Neither is a pass. `core.evaluate`'s `lag_samples=4` dilation is not applied. `rate()[1m]` will smear a single error into neighboring scored rows; a neighbor with no user impact that flags is `false_positive`. The judge sets return column `smear` when the outcome is `false_positive` and another judged bin whose `t` is within 60 seconds is impact. `smear` does not change the outcome. Ties at `tolerance_s` are defined under Corroboration.

### Entropy engine

Canonical module: `src/sre_pca/entropy.py`. Morning images copy that file to `/srv/entropy_draw.py` and import it lazily, on arm, so a missing file cannot stop lessons 1–3 from serving. No new package. SplitMix64 is integer arithmetic, the same on this Windows host and in `python:3.12.8-slim-bookworm`. Do not use `numpy` Generator, `random.Random`, or a network call. `random.random()` stays on the disarmed path only, so lesson 2's rates do not change.

```python
MASK64 = (1 << 64) - 1

def splitmix64(x: int) -> int:
    z = (x + 0x9E3779B97F4A7C15) & MASK64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
    return (z ^ (z >> 31)) & MASK64

def mix(seed: int, stream: int, n: int) -> int:
    """Uniform 64-bit word. n=0 is reserved for the stream's width."""
    x = seed + (0xD1B54A32D192ED03 * stream) + (0x9E3779B97F4A7C15 * n)
    return splitmix64(x & MASK64)

def width(seed: int, stream: str) -> int:
    """Sparsity exponent, 4..12 inclusive. A function of the seed, not a lesson constant per fault."""
    return 4 + (mix(seed, STREAMS[stream], 0) % 9)

def fires(seed: int, stream: str, n: int) -> bool:
    if n < 1:
        raise ValueError("n starts at 1; n=0 selects the width")
    word = mix(seed, STREAMS[stream], n)
    return (word & ((1 << width(seed, stream)) - 1)) == 0

def disk_fraction(seed: int, stream: str, n: int) -> float:
    """0 when the draw does not fire, else (byte + 1) / 256 in (0, 1].

    The caller passes the n it already allocated for this disk stream.
    This function does not allocate another index. It calls mix once via fires
    and once more for the magnitude, both with that same n.
    """
    if not fires(seed, stream, n):
        return 0.0
    word = mix(seed, STREAMS[stream], n)
    byte = (word >> width(seed, stream)) & 0xFF
    return (byte + 1) / 256

def new_seed() -> int:
    return int.from_bytes(os.urandom(8), "big")
```

`STREAMS` is a fixed table of small integers, not `hash()`, which Python randomizes per process:

| Stream | Id | Who calls it |
|---|---|---|
| `publish_throttle` | 1 | `queue.publish`, one word per attempt |
| `pull_skip` | 2 | `worker._once`, one word per loop entry, including an empty queue |
| `poison` | 3 | `worker._once`, one word per delivered message, and only if `pull_skip` did not fire |
| `deadlock_read` | 4 | `store._in_slot(True)` on `/read` |
| `deadlock_write` | 5 | `store._in_slot(True)` on `/write` |
| `disk_read` | 6 | `/read` |
| `disk_write` | 7 | `/write` |
| `disk_changes` | 8 | `/changes` (sync), delay only |
| `disk_latest` | 9 | store `/latest`, delay only; catalog does not call this route |
| `files_read_500` | 10 | `files._maybe_fail` on `/read` |
| `files_read_429` | 11 | same |
| `files_read_404` | 12 | same |
| `files_upsert_500` | 13 | `files._maybe_fail` on `/upsert` |
| `files_upsert_429` | 14 | same |
| `files_upsert_404` | 15 | same |
| `auth_issue` | 16 | `auth._mint(None)`, one call per client cycle (see below) |
| `auth_refresh` | 17 | `auth._mint(previous)`, one call per client cycle |

Width 4 is p = 1/16. Width 12 is p = 1/4096. The lesson author does not pick a third number per mechanism. The support is a sparsity constraint, and it is the part of this design that has to be defended in the open:

- Width 0 is a rectangle (every attempt fails). Widths 1–3 (p = 1/2, 1/4, 1/8) fill the pool. `POOL_SIZE` is 8 and `LOCK_HOLD_S` is 0.30 s, so a deadlock coin at 1/2 holds every user read for 300 ms and returns 500. Every bin is impact and the sort is trivial.
- Width 13 or more, at 20 attempts/s over 60 minutes (72,000 tries), expects fewer than 9 events on that stream. The mechanism is then a curiosity, not a sort. Auth is not a 20/s stream; see the cycle gate.
- At width 4 and 20/s, a publish or store stream expects 1.25 events/s, about 19 per 15-second bin before retries. At width 12 it expects about 0.07 events per bin, about 18 in the hour. The seed picks a different width per stream, so one run's law is not the next run's law. That is "a different result each live run" for an unseeded seed. It is not a different law inside one run.

Conditional on the seed, each stream's word is an i.i.d. Bernoulli trial with constant `p = 2**(-width)`. SplitMix64 does not make a length-4096 arithmetic progression exactly uniform in the low bits, so a test must not expect `4096 >> width` fires (seed 1, stream 1, width 4 fires 237 times in `n = 1..4096`, not 256). The operational difference from alternative (c) is not "the expectation is unknowable." An operator who copies the seed at minute 0 can write the widths down before the hour ends. The difference is that nothing posts a rate, nothing emits `ON`, a retry consumes a new word, and the seed is not a Prometheus label. The judge scores user-visible bins, which a pinned seed does not determine: k6 `Math.random()` and thread timing are outside `fires`.

Two words are written into the engine test so `fires` is checked against the mask, not against a second call to `fires`. Seed `1`, stream id `1`, `n=1`: word `0xd11f5a75f7215b2a`, width `4` (the width word `mix(1, 1, 0)` is `0x6078bf180ff8632f`), low nibble `0xA`, `fires` is false. The first firing index on that stream is `n=22`, word `0x732f850a885d2cc0`. `disk_fraction` on that same word is `205/256` (magnitude byte `0xCC` is 204). Do not re-derive the expected bit by calling `fires`.

`decide_files(fired_500, fired_429, fired_404) -> int | None` returns 500, 429, 404, or `None`, in that precedence, matching the order in `files._maybe_fail`. Three streams, not one roll. A disarmed files process keeps the single `random.random()` roll and the existing rates, including `missing_rate`, which `describe_fault` does not expose but the process already implements.

`disk_fraction` does not sleep. `store._in_slot` sleeps `fraction * DISK_S_AT_FULL` with the existing 0.15 constant. A spike is at most 150 ms. That cannot, by itself, cross the 0.25 s user-latency bar. Disk is on the menu because the code path is real. It is user impact only when the user histogram actually crosses the bar (stacked with a retry backoff or a slow neighbor). A few milliseconds, and a lone 150 ms spike, do not count.

Deadlock on `/changes` and `/latest` stays impossible. `rate = deadlock_rate if transactional else 0.0` becomes "draw deadlock only when `transactional` is true". Disk still applies on the sync path, as it does today, and is counted on its own stream so a sync delay is not labeled a user-read delay.

### Per-transaction behavior, disarmed versus armed

Arm is `POST /fault/entropy?seed=<u64>&on=true` on all nine morning bases. Disarm is `on=false` or any `/fault/reset`. Reset of the demo app stays first (`fault.set_fault("reset")`), then morning bases, timeout 1.0, a closed port ignored. `morning_bases()` today is batch, worker, queue, store, files, and auth. Catalog (`:8027`), checkout (`:8028`), and sync (`:8026`) gain the same reset. Their current `/fault/reset` returns `{"ok": true}` and stays a no-op when entropy was never armed, so lesson chapter boundaries only pay three extra local calls.

While disarmed, every existing `/fault/*` rate and boolean behaves as it does on `696e7e0`'s module 4 code. `morning_fault_active` and `store_disk_used_frac` move only under those rectangles. While armed, the process-wide fields are ignored and left at their reset values, and `morning_fault_active` stays 0 for every type. The Injected faults panel on **SRE PCA Lab - Morning** stays empty on purpose. The overlay is not the answer. `store_disk_used_frac` is set to the fraction of the latest slot acquisition, including 0. Prometheus scrapes that gauge every 5 seconds (`prometheus.morning.yml`), and `MORNING_HOP_QUERIES["store_disk_used_frac"]` is `max(store_disk_used_frac{job="store"})` over the scraped samples. That is a last write the scrape happened to see, not the bin max. The judge's disk tag uses the sidecar field `disk_read_s_max`. The flat floor on the gauge is allowed to disagree with that max; see the floor table. `auth_refresh_total{result="fail"}` still increments, because that counter already exists and is the hop series `auth_refresh_failures`. No new Prometheus series are registered. Bin histograms are process dicts, not `prometheus_client` metrics.

Each armed service has its own `counter_lock` and a `dict[str, int]` of per-stream counters. Arm zeros every counter. `state_lock` is not the counter lock. Today `store._in_slot` copies `disk_used` under `state_lock` and only then rolls `random.random()`, outside the lock. The armed path must not do that with `n`: two threads would share an index. Allocate under `counter_lock`, release it before any sleep or HTTP, then draw.

```python
def take(stream: str) -> int:
    """Next n for this stream only. n starts at 1. Do not hold the lock across sleep."""
    with counter_lock:
        counters[stream] = counters.get(stream, 0) + 1
        return counters[stream]
```

A store `/read` (transactional) takes two streams and therefore two indexes. `disk_fraction` is called with the disk index already taken. It must not call `take` again.

```python
n_dead = take("deadlock_read")
n_disk = take("disk_read")
dead = fires(seed, "deadlock_read", n_dead)
frac = disk_fraction(seed, "disk_read", n_disk)  # same n_disk, no second take
```

`/write` uses `deadlock_write` and `disk_write`. `/changes` and store `/latest` take only their disk stream. Deadlock is not drawn when `transactional` is false. `/changes` is how sync reads, so a sync-path delay is not a user-read delay.

| Service | Armed branch | Existing branch kept |
|---|---|---|
| `queue.publish` | `take("publish_throttle")` then `fires` → 429, before the message is appended. One word per attempt, so the two retries are new words | `throttle_rate` |
| `worker._once` | `take("pull_skip")` on every loop entry, including the iteration that would have slept 0.05 s because the queue was empty. A fire takes the current `if not pulling` branch (sleep 0.05 s, return) without clearing `ack_on`. It does not stick for the next loop. A delivered message then `take("poison")` and nacks with no write. No poison word when the skip fired or `/next` returned nothing | `ack_on`, `poison_rate` |
| `store._in_slot` | two takes on `/read` and `/write` as above; disk only on `/changes` and `/latest` | `deadlock_rate`, `disk_used` |
| `files._maybe_fail` | three takes (`files_read_500`, `files_read_429`, `files_read_404`, or the upsert trio) then `decide_files` | one-roll rates |
| `auth._mint` | one `take` of `auth_issue` or `auth_refresh` per HTTP call. A fire returns 401 and does not store the token. Clients, not this function, stop calling for one TTL after a failure | `refresh_fail` |
| `batch._publish` | no coin. `BATCH_INTERVAL_S` stays 0.05. Each attempt already hits queue. Count ok, absorbed (a later attempt got 200), gave up. `last_id` still advances only after HTTP 200 | unchanged control flow |
| `catalog`, `checkout` | no user-edge failure coin. A request whose token is still fresh (`time.time() < token_exp - 1`) does not call auth and does not draw a token word. They record the user outcome | disarmed `_authorized` unchanged |
| `sync` | no upsert coin. Same auth cycle gate as catalog. Record upsert results. Do not record a cursor snapshot; the judge does not read one | disarmed `_authorized` unchanged |

`pull_skip` is not lesson 1's stuck ack. Lesson 1 sets `ack_on` false for the whole `stuck` chapter, so `_once` never calls `/next`, depth integrates (mean about 5900), and DLQ stays 0. The armed branch leaves `ack_on` true and skips a single loop when that loop's word fires, including idle loops. The skip does not stick. At width 4, a busy worker that sometimes sleeps an extra 0.05 s still runs far above 20 messages/s. Depth is not expected to match lesson 1. Skips are still recorded. If they do not hurt the user, they are not impact. Do not raise the skip rate, and do not hold `ack_on` false, to force a backlog.

Auth is the sticky mechanism, and the width table must not treat it as 20 attempts/s. Healthy clients call auth about once per `AUTH_TTL_S` (default 8 s) minus the 1 s freshness margin, so about one draw per process per 7 s. Catalog, checkout, and sync each have their own token and their own cycle. If a failed `_mint` left `token_exp` unchanged, the next user request would call `/refresh` again, and the number of failures before a success would be geometric in `1/p`. At width 12, `p = 1/4096`, one unlucky refresh is thousands of user 401s, not one bin. That is rejected.

Armed clients (catalog, checkout, sync `_authorized` only; the disarmed branch stays the code lesson 2 runs) use this gate. `token_exp` already starts at `0.0` in those three modules. `next_auth_draw` starts at `0.0` beside it. Leaving the name unset raises `NameError` on the first request, before any draw.

```python
token_exp = 0.0
next_auth_draw = 0.0

def _authorized() -> bool:
    if time.time() < token_exp - 1.0 and token is not None:
        return True  # fresh token: no auth call, no word
    if time.time() < next_auth_draw:
        return False  # previous cycle failed; 401, no new word
    ok = _call_issue_or_refresh()  # exactly one HTTP call, one word inside auth
    if ok:
        next_auth_draw = token_exp - 1.0
        return True
    next_auth_draw = time.time() + TTL_S  # TTL_S is AUTH_TTL_S, default 8
    return False
```

One failed word then suppresses further auth calls on that process for 8 s. User requests in that window with no fresh token return 401 and do not draw. The other two processes are unaffected. A width-12 auth stream expects about `(3600/7)/4096 ≈ 0.08` failures per process over the hour, each worth at most 8 s of 401s on that one client, not an hour pinned to 401. Width 4 expects on the order of 30 such windows per process per hour. Disarmed `refresh_fail` does not set `next_auth_draw`. Lesson 2's chapter-long 401s stay chapter-long.

The hold does not stop at a bin boundary. A failure in the last 8 s of a 15 s bucket keeps returning 401 into the next bucket, and those later requests do not call auth, so that next bin's `refresh_fail` and `issue_fail` stay 0. Catalog and checkout raise a user 401 only when `_authorized` returns false (`HTTPException(status_code=401)` on `/api/item`, `/api/latest`, and checkout). There is no other user 401. The `auth` tag is `status_401` by itself. It does not require a same-bin mint failure. The bin that contained the call still records `refresh_fail` or `issue_fail`. The following bin is still auth. A new sidecar hold-count would say the same thing and is not added.

A user request does not grow an eleventh fault. When its token is fresh it draws nothing at auth. It still causes a store `/read` (two words) and, for checkout, a files read (three words per attempt). A coin on the user edge would be a new client fault. Catalog and checkout still allocate a bin record per user request so `user_n` is the count of user outcomes, not the count of auth words.

Catalog and checkout `metrics_middleware` already skips `/metrics`, `/healthz`, and any path that starts with `/fault`. It must skip any path that starts with `/entropy` the same way. The collector's `GET /entropy/bins` every 15 seconds would otherwise be a fast 200 inside `user_req_rate`, the status ratios, `user_lat_p95`, and `user_inflight` (`job=~"catalog|checkout"`), and inside sidecar `user_n` if that count is taken in the same middleware. Other morning services do not run this user middleware. Bin histograms stay plain dicts in the process. They are not `prometheus_client` metrics. A text-contract test fails if any of the nine mains registers a `Counter`, `Gauge`, `Histogram`, or `Summary` whose name contains `entropy`. The seed may appear on `GET /fault` and must not appear as a Prometheus label.

Write deadlock is user-visible as catalog 404, not as user 5xx. Publish has already advanced `last_id`. The worker retries the write twice (sleep 0.05 s, then 0.10 s) and nacks. `/api/latest` then reads a cursor the store does not have and, after two 25 ms retries, returns 404. Read deadlock is user 5xx on whichever of catalog or checkout issued the `/read`. Pool exhaustion is HTTP 503 from `store._in_slot` (`POOL_WAIT_S` is 2.0 s), which catalog and checkout pass through as 503, and the user 5xx ratio counts it. Sync's `/changes` does not deadlock, so `sync_error_ratio` stays a files signal, not a lock signal, for the same reason as lesson 2.

Files 404 on checkout is immediate: `_files_read` returns 404 without retrying, and the handler raises user 404. `hot-1` being seeded does not matter because `_maybe_fail` runs before the map lookup. Files 429 and 500 can be absorbed by the two extra attempts. Absorption is not a 5xx symptom. The sidecar field `checkout_files_final` stores the status the user received, not the raw files status. Checkout maps an exhausted files 500, 502, or 503 to user **502** (`services/checkout/main.py`). The sidecar key is `"502"`. There is no `"500"` key on `checkout_files_final`. A store 500 on checkout stays user 500 (`status if status >= 400`). A store 503 stays user 503.

`files_upsert["500"]` counts a row whose final outcome was give-up after a 500, not an attempt that a later attempt absorbed. An absorbed 500 increments `files_upsert["absorbed"]` only. `files_upsert["gave_up"]` counts rows sync abandoned after the last attempt failed, whatever the last status was. Sync's Prometheus counter `sync_requests_total` still increments on every attempt. The sidecar is not that counter. Using the Prometheus counter as `files_upsert["500"]` would open the `sync_error_ratio` gate on a row sync recovered.

Poison of a message that is not the current cursor does not 404 `/api/latest` once a newer key is written. The sidecar does not infer 404 from `poison_nack`. Catalog records `latest_404` only when it actually returned 404.

`BATCH_INTERVAL_S` stays 0.05. That sleep is a producer clock. It is not a fault wave, and it is also not a draw. `BATCH_SPIN_S` stays 0.012. Batch CPU remains the healthy job (`batch_cpu` in the wider fit) and is not a cause tag. The publish attempt's entropy is the queue word, one per attempt.

### Seed, manifest, and collector

```python
manifest["entropy"] = {
    "engine": "splitmix64-v1",
    "seed": "0123456789abcdef",   # 16 lowercase hex chars, from os.urandom(8)
    "bins": "reports/runs/<run_id>.entropy.jsonl",
    "armed_at": "<UTC iso>",
    "disarmed_at": None,
}
```

The seed is written and flushed before the pipeline is turned on, so a crash still has it. `scenario --seed <hex>` exists for a test and for an operator replay of the law. The lesson commands do not pass it. A pinned seed replays `fires(seed, stream, n)`. It does not replay k6 `Math.random()` or scheduler interleaving, so two live runs with `--seed` still differ in the JSONL. Unseeded runs call `new_seed()`. Seed tests do not assert judge outcomes. The JSONL is the realization the judge reads.

Order inside `_run_chaos`, which is what the event list above is the log of:

1. `set_fault("reset")`.
2. `_start_chapter` (`chapter chaos start`).
3. Write `entropy.seed` and flush the manifest. `armed_at` is set only after every base verifies.
4. `arm_entropy`. On any failure, disarm all nine and raise. Do not start the hour half-armed.
5. Log `entropy seed=<hex> armed`.
6. `set_fault("pipeline", "on")` with `regime_hold`, which logs `regime pipeline=on hold` and does not set `baseline_end`.
7. PR 4 calls `collect`, whose default is a no-op. PR 5 replaces that default with the collector thread. The thread is not started by PR 4.
8. Sleep 60 minutes.
9. PR 5: one `close=1` per service, then append any JSONL line whose `t` is not already in the file, including the partial bucket. PR 4 does not do this.
10. `set_fault("reset")`, which disarms. Log `regime pipeline OFF`, `_end_chapter`, `scenario done`.

Ctrl+C still closes the chapter, resets, and logs `interrupted - faults reset`. It does not leave entropy armed.

`fault.arm_entropy` must not let `call_at`'s `SystemExit` kill the process. `call_at` raises `SystemExit` on HTTP errors and timeouts (`src/sre_pca/fault.py`). Scenario code today only catches `KeyboardInterrupt`. A 404 is the designed failure when the operator skips the image rebuild. Catch `SystemExit`. `POST /fault/entropy?on=false` to all nine bases, including bases that were never posted, and swallow `SystemExit` on those disarms. Then raise `RuntimeError` chained from the original `SystemExit`. Do not raise before the posts. Raising first skips the disarm and leaves the half-armed run this paragraph exists to prevent. The test stubs `call_at` to `SystemExit` on the third base and asserts `on=false` was attempted for every base before the exception that leaves the function is `RuntimeError`, not `SystemExit`.

`morning_bases()` today is the six URLs in `_MORNING` (batch `:8022`, worker `:8024`, queue `:8021`, store `:8023`, files `:8025`, auth `:8020`). Catalog `:8027`, checkout `:8028`, and sync `:8026` are not in that map. Add them on a separate entropy-reset list that both `_reset_morning` and `arm_entropy` walk, nine bases total. Do not add an `entropy` kind to `describe_fault`, and do not make `target_for` return those three for an existing fault kind. `sre-fault entropy` is not a lesson command.

### Bin owners

One owner emits each field. Two owners must not emit the same field. A process omits fields it does not own. Unknown extra fields are ignored. There is no `impact` boolean, no token, no payload, and no raw latency sample. `v` is `1`. The files process does not emit `files_upsert`. Store still draws `disk_write` and `disk_changes`; the judged schema does not contain `disk_write_s_max` or `disk_changes_s_max`. The judge does not read a cursor. `cursor_seq`, `store_max_seq`, and `sync.cursor` are not fields.

| Owner | Fields | Merge | HTTP failure |
|---|---|---|---|
| catalog | `user_n.catalog`, `user_status.catalog`, `user_hist.catalog`, `latest_404` | copy; `latest_404` is that owner's integer | `gap` includes `"catalog"` |
| checkout | `user_n.checkout`, `user_status.checkout`, `user_hist.checkout`, `checkout_files_final` | copy. `checkout_files_final` is the status checkout returned to the user. Key `"502"`, never a raw files `"500"` | `"checkout"` |
| store | `store_read_status`, `disk_read_s_max`, `pool_wait_s_max` | status object copied; the two `*_max` fields are max | `"store"` |
| batch | `publish` `{ok, throttle, absorbed, gave_up}` | copy the sums for that closed bin | `"batch"` |
| worker | `worker` `{skips, poison_nack, write_fail_nack, ack}` | copy. The judge reads `skips`. `poison_nack` is recorded so a test can show it is not a tag by itself | `"worker"` |
| queue | `dlq`, `queue_depth_end` | `dlq` is the count of DLQ increments inside the bin, not the lifetime `queue_dlq_total`. `queue_depth_end` is the depth at close | `"queue"` |
| sync | `files_upsert` `{500, 429, 404, absorbed, gave_up}` | copy. `"500"` is unabsorbed give-up only | `"sync"` |
| auth | `auth` `{issue_fail, refresh_fail, refresh_ok}` | copy | `"auth"` |

`user_hist.bounds` is not owned. Both user processes use the existing edges `(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5)` plus `+Inf`. The collector writes `bounds` once onto the merged line. Each owner emits a raw, non-cumulative array of length 11. The cell whose upper edge is `0.25` is `(0.1, 0.25]` and is not slow. Slow cells are the ones whose upper edge is `0.5`, `1`, `2.5`, `5`, or `+Inf`.

`merge_owner_payloads(payloads, *, bounds) -> dict` lives next to `corroborate` and is what PR 2 tests. `payloads` maps the eight owner names to a dict or to `None`. `None` means the HTTP call failed: append that owner to `gap` and do not zero-fill. A successful payload that omits an owned field is the same as `None` for that owner (a quiet catalog is a present object of zeros, not a missing object). A repeated top-level field, or a repeated nested key under `user_n` / `user_status` / `user_hist`, raises `ValueError`. Counters are copied from the one owner that owns them, which is the sum for that bin. `disk_read_s_max` and `pool_wait_s_max` use max. `queue_depth_end` is the snapshot. Every payload that includes `t` must carry the same `t`. The merged object sets `v` to `1` and `gap` to the sorted owner names that failed. A non-empty `gap` is `lost_gap` even when the other owners showed errors.

Checked-in contract, not under `reports/`: `tests/fixtures/chaos_bin_v1.json`. PR 2 adds the file and `merge_owner_payloads`. PR 3's payloads and PR 5's collector must match it. PR 5 splits this object by the owner table, merges, and asserts equality. The seed is not in the file. The hand-computed outcome, with a one-row scores frame that flags `user_5xx_ratio` at `0.20`, is `hit`: catalog user 500 is 2, store read 500 is 2, no other status-5xx explainer, histogram slow-cell mass is 1 of 140 requests so latency is not set. This is the normative merged line:

```json
{
  "v": 1,
  "t": "2026-12-01T18:00:00+00:00",
  "gap": [],
  "user_n": {"catalog": 100, "checkout": 40},
  "user_status": {
    "catalog": {"200": 98, "401": 0, "404": 0, "429": 0, "500": 2, "502": 0, "503": 0},
    "checkout": {"200": 40, "401": 0, "404": 0, "429": 0, "500": 0, "502": 0, "503": 0}
  },
  "user_hist": {
    "bounds": [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5],
    "catalog": [40, 30, 15, 8, 4, 2, 1, 0, 0, 0, 0],
    "checkout": [20, 10, 5, 3, 1, 1, 0, 0, 0, 0, 0]
  },
  "latest_404": 0,
  "store_read_status": {"200": 138, "404": 0, "500": 2, "503": 0},
  "checkout_files_final": {"200": 40, "404": 0, "429": 0, "502": 0, "absorbed": 0},
  "publish": {"ok": 20, "throttle": 0, "absorbed": 0, "gave_up": 0},
  "worker": {"skips": 0, "poison_nack": 0, "write_fail_nack": 0, "ack": 20},
  "dlq": 0,
  "disk_read_s_max": 0.0,
  "pool_wait_s_max": 0.0,
  "files_upsert": {"500": 0, "429": 0, "404": 0, "absorbed": 0, "gave_up": 0},
  "auth": {"issue_fail": 0, "refresh_fail": 0, "refresh_ok": 0},
  "queue_depth_end": 0
}
```

### Close and poll

Services bucket by `int(time.time()) // 15 * 15` (UTC epoch, the same 15-second grid as `--step 15s`). One bucket is open, in memory. Closed bins stay in a list for the life of the process, until `/fault/reset`. Nothing deletes a closed bin and nothing acknowledges one. While disarmed, the process emits no bins. The healthy prefix is Prometheus rows, not sidecar lines. The first bucket opened after arm is still labeled with the epoch floor, which can be up to 15 s before `armed_at`. Its counts are post-arm only. Do not rewrite that `t` to `armed_at`: the nine processes arm a moment apart, so nine private timestamps would fail the same-`t` merge, and a label off the 15 s grid walks the Prometheus join outside `tolerance_s` 7.5. The judge keeps the bucket because `t + 15 s > armed_at`.

`GET /entropy/bins?since=<unix>&close=0` is the default. It returns closed bins with `t >= since` and does not include the open bucket. It does not delete. A second call with the same `since` returns the same lines.

`GET /entropy/bins?since=<unix>&close=1` closes first, then returns that same filtered list. If the open bucket's `t` is not already in the closed list, append it even though 15 seconds have not elapsed, then open the next epoch bucket. A second `close=1` does not append that `t` again.

PR 5's collector, during the hour, polls `close=0` every 15 seconds. It appends a JSONL line only for a `t` it has not yet written. A service that returns no object for that `t` is `None` in the merge (a gap), not a zero-filled owner. After the 60-minute sleep, one `close=1` per service, then write any new line, including the partial. Path `reports/runs/<run_id>.entropy.jsonl`. `reports/*` is gitignored and `reports/.gitkeep` is kept, so the file is not committed. It is not a PCA column, not a Grafana query, and not in `prometheus.morning.yml`.

Reset runs after that final write. Resetting first would drop the open bucket.

Volume: 240 lines, on the order of 1–2 KB each, under 0.5 MB. Keeping every request for an hour at 40 transactions/s and 200 bytes would be about 30 MB and is rejected.

### How a request moves

```mermaid
sequenceDiagram
    participant K6 as k6 constant 20 rps
    participant Cat as catalog or checkout
    participant Auth as auth
    participant Store as store
    participant Files as files
    participant Batch as batch
    participant Queue as queue
    participant Worker as worker
    K6->>Cat: item, latest, or checkout
    opt token stale and the cycle gate allows a call
        Cat->>Auth: issue or refresh, one word inside auth
    end
    Note over Cat: fresh token: no auth call and no auth word
    Cat->>Store: /read, deadlock draw and disk draw
    opt checkout only
        Cat->>Files: /read, up to 3 draws
    end
    Note over Cat: user status and latency land in this 15s bin
    loop every BATCH_INTERVAL_S 0.05
        Note over Batch: the 0.05s sleep is not a draw
        Batch->>Queue: publish, one throttle draw per attempt
        Worker->>Queue: /next, unless this loop's pull_skip word fired
        Worker->>Store: /write, deadlock draw and disk draw
        Worker->>Queue: ack, or poison nack, or write-fail nack
    end
    Note over Files: files draws on checkout read and on sync upsert; sync has no coin of its own
```

```mermaid
flowchart LR
    subgraph host [Host scenario process]
        Seed[os.urandom seed]
        Manifest[reports/runs/id.json]
        JSONL[reports/runs/id.entropy.jsonl]
    end
    subgraph nine [Nine morning services]
        Draw[entropy.py fires per attempt]
        Bins[in-memory 15s counters]
    end
    subgraph pca [Existing fitter, unchanged]
        Prom[Prometheus 15s]
        Fit[morning-user and morning]
        Scores[scores.csv]
    end
    Seed --> Manifest
    Seed --> Draw
    Draw --> Bins
    Bins --> JSONL
    Prom --> Fit --> Scores
    JSONL --> Judge
    Scores --> Judge[chaos judge]
    Manifest --> Judge
    Judge --> Out[reports/module4-chaos-judge]
```

The judge never writes back into `FEATURE_SETS`. Prometheus scrapes stay the morning file: nine morning jobs plus prometheus, node, otel-collector, otel-app-metrics, and idle demo-app. `/entropy/bins` is not a scrape target. Catalog and checkout also exclude `/entropy` from the user middleware, so the collector's polls are not inside `user_req_rate` or sidecar `user_n`. The disk tag does not read `store_disk_used_frac`; that gauge remains a scraped last write and is allowed to disagree with `disk_read_s_max`.

### Corroboration

`sre_pca.chaos_judge.corroborate(scores, raw, bins, *, tolerance_s=0.0) -> DataFrame` is a pure function. Tests call it with `tolerance_s=0` and an index that matches exactly. The live CLI uses `tolerance_s=7.5` (half a step) so a service bucket and a Prometheus timestamp that differ by scrape alignment can still pair. Distance is absolute seconds. A scored row pairs to at most one bin. Greedy assignment takes the smallest distance first, and a tie breaks toward the earlier bin `t`. A scored row outside `tolerance_s` of every remaining bin stays unpaired. An in-scope bin that loses the pairing is `lost_impact` or `lost_quiet`, not a copy of its neighbor.

Scope is bins whose interval overlaps the armed window: `t + 15 s > armed_at` and `t < scenario.end`. `t` stays the epoch floor. The first armed bucket is in scope even when `t < armed_at`, because that bucket has no pre-arm counts. A bucket with `t + 15 s <= armed_at` is not judged. The load pad and the post-scenario pad are not judged. Services emit no bins while disarmed; the prefix the fit may have trained on is Prometheus, not the JSONL. Seed tests do not assert these outcomes. The fixture under Tests is the one checked-in bin whose outcome is hand-computed.

**Gap.** `gap` non-empty → `lost_gap`. Not a pass, whether or not the partial counts showed errors.

**Symptoms**, from user edge counts only:

- `status_5xx` if the sum of catalog and checkout statuses 500, 502, and 503 is at least 1. Any other 5xx key in the object counts too.
- `status_401`, `status_404`, `status_429` the same way, threshold 1.
- `latency` if `(user_n.catalog + user_n.checkout) >= 20` and the pooled slow fraction is at least 0.05. Slow mass is the sum, over catalog and checkout, of raw non-cumulative cells whose upper edge is `0.5`, `1`, `2.5`, `5`, or `+Inf`. The cell whose upper edge is `0.25`, which is `(0.1, 0.25]`, is not slow. The fraction is `(catalog slow + checkout slow) / (catalog n + checkout n)`. It is not "either service" and it is not an interpolated p95. Below 20 requests the latency symptom is false; status symptoms still count.

A bin is impact if any symptom is set. One user-visible 401, 404, 429, or 5xx is enough. The lesson's exclusion is internal work the user does not feel, not a minimum cluster size. Absorbed throttle, absorbed files 429/500, poison on a key that is not still the cursor, disk under the latency bar, deadlock on a write that did not surface as `latest_404`, and sync stall on seeded `hot-1` produce no symptom and are not impact.

**Tags** are mechanisms. One mechanism is one tag, including when it explains both a status and the latency. There is no `pool_latency`, no `retry_latency`, no `files_missing`, and no `files_read`. There is no poison tag. Poison is impact only when catalog records `latest_404`. `dlq_rate` can name that bin only when `cursor_ahead` is set and `dlq >= 1`. `dlq` is the bin delta.

| Tag | Set when |
|---|---|
| `auth` | `status_401`. Catalog and checkout produce a user 401 only from the cycle gate, including the 8 s hold that does not call auth. A same-bin `refresh_fail` or `issue_fail` is not required. Those counters still record the bin where `_mint` actually failed |
| `deadlock` | `store_read_status["500"] >= 1`. The 0.30 s hold is inside the user request, so this tag explains `status_5xx` and, when `latency` is set, latency. Write deadlock is not this tag. It surfaces as `cursor_ahead` when catalog returns 404 |
| `pool` | `store_read_status["503"] >= 1`, or (`latency` and `pool_wait_s_max >= 0.25`). One tag. A 503 already observed pool wait before the raise (`POOL_WAIT_S` is 2.0 s), so that wait must not create a second tag. A wait of 0.01 s to 0.25 s is not this tag. `store._in_slot` observes every acquire, including the ones that get a slot, and a 10–50 ms wait behind a 0.30 s deadlock hold is a neighbor of deadlock, not a second mechanism |
| `files` | checkout's user-visible files outcome: `checkout_files_final["429"] >= 1`, or `["502"] >= 1`, or `["404"] >= 1`, or (`latency` and `["absorbed"] >= 1`). `"502"` is the status the user got after files 500/502/503 exhausted retries. Absorbed-only, with no 429, 502, or 404 and with latency false, does not set the tag |
| `disk` | `latency` and sidecar `disk_read_s_max >= 0.10`. Not the Prometheus gauge |
| `cursor_ahead` | `latest_404 >= 1` |

Which mechanisms explain which symptom, and only that symptom:

| Symptom | Explainers that count |
|---|---|
| `status_5xx` | `deadlock`; `pool` if `store_read_status["503"] >= 1`; `files` if `checkout_files_final["502"] >= 1`. Absorbed-only files does not explain a 5xx |
| `status_404` | `cursor_ahead`; `files` if `checkout_files_final["404"] >= 1` |
| `status_429` | `files` if `checkout_files_final["429"] >= 1` |
| `status_401` | `auth` |
| `latency` | `deadlock` if the deadlock tag is set; `pool` if `store_read_status["503"] >= 1` or `pool_wait_s_max >= 0.25`; `files` if `checkout_files_final["absorbed"] >= 1`; `disk` if `disk_read_s_max >= 0.10` |

Zero explainers for the symptom the series is about is `fail_wrong`. One is `hit` when the flat check did not fire. Two or more is `fail_ambiguous`.

`files_upsert` moving while every checkout files final is 200 and latency is false does not set `files`. Sync can be on fire and the user can be fine, because the load never reads a key that only sync creates.

**Names.** A symptom series counts only the explainers of that symptom. A hop is not ambiguous merely because another mechanism is also present, except `queue_depth`.

| `top_contributor` | Hits when |
|---|---|
| `user_5xx_ratio` | exactly one `status_5xx` explainer |
| `user_404_ratio` | exactly one `status_404` explainer |
| `user_429_ratio` | the `files` 429 explainer is present. Zero is `fail_wrong` |
| `user_401_ratio` | `auth` explains `status_401` |
| `user_lat_p95` | exactly one latency explainer |
| `store_lock_wait` | `deadlock` explains a present symptom (5xx or latency) |
| `store_pool_wait` | `pool` explains a present symptom: a 503, or latency with `pool_wait_s_max >= 0.25`. A scraped value above 0.01 s with no such explainer is `fail_wrong` |
| `store_disk_used_frac` | `disk` explains latency. The flat check on this row reads the Prometheus gauge, which may disagree with `disk_read_s_max` |
| `auth_refresh_failures` | `auth` explains `status_401` |
| `dlq_rate` | `cursor_ahead` and `dlq >= 1` |
| `queue_depth` | `cursor_ahead` and (`worker.skips >= 1` or `queue_depth_end >= 10`) and `deadlock` does not explain a present symptom. If deadlock does, `fail_ambiguous` |
| `sync_error_ratio` | `files` explains a present user symptom and (`files_upsert["500"] >= 1` or `files_upsert["gave_up"] >= 1`). An absorbed upsert 500 does not open this gate |

Empty claim, `fail_wrong` unless the flat check already fired on an impact row: `user_req_rate`, `user_inflight`, `catalog_cpu`, `checkout_cpu`, `batch_cpu`, `sync_lat_p95`. There is no files-read hop series. A checkout files 502 that never failed an upsert cannot be named `sync_error_ratio`. The wider fit then has nothing true to say except by luck on a user symptom series, and only when that symptom has exactly one explainer. That is the instrumentation gap lesson 2 did not have, because `files_errors=1` hit read and upsert together. Do not close it by adding a query.

**Flat, checked before the claim.** `raw` is the preprocessed frame for that fit, same index as `scores`. If the column is absent (coverage drop), the name cannot be flat or a hit; the row would not have been scored under that name. If the value is at or under the floor, outcome is `fail_flat` and the claim is not consulted. Floors are absolute, taken from the recorded lessons, not from this run's training percentile. A training percentile would call a real 0.30 5xx ratio "flat" whenever the first 40 percent was just as bad, and would hide the flat-series bug the lesson is trying to count.

| Series | Flat at or under | Why this floor |
|---|---|---|
| `user_5xx_ratio`, `user_404_ratio`, `user_429_ratio`, `user_401_ratio`, `sync_error_ratio` | 0.01 | below the lesson 2 moves (0.19, 0.33, 0.94, 0.95) |
| `user_lat_p95`, `sync_lat_p95` | 0.05 s | healthy batch p95 was about 0.046 s |
| `catalog_cpu`, `checkout_cpu` | 0.05 cores | stuck checkout CPU was about 0.009 |
| `queue_depth` | 10 messages | a live queue sits near 0; lesson 1 stuck was thousands |
| `dlq_rate` | 0.01 /s | stuck lesson DLQ was 0 |
| `store_lock_wait` | 0.01 s | success observe is 0.001 s; deadlock observe is 0.30 s |
| `store_pool_wait` | 0.01 s | lesson 2 stayed about 0.00095 s. This floor is only the flat check on the scraped series. It does not set the `pool` tag and it does not explain latency |
| `store_disk_used_frac` | 0.05 | a posted 0.25 was the lesson 3 rectangle; a flap near 0 is not a move |
| `auth_refresh_failures` | 0.01 /s | `rate()[1m]` of one refresh failure is about 1/60, about 0.017/s. Lesson 2's rectangle was about 21/s. A 0.1/s floor, copied from that rectangle, would mark every one-cycle auth hop `fail_flat` |

`batch_cpu` has no floor. The healthy job sits near 0.26 cores, which would clear a low floor and still be the wrong name.

`fail_flat` is only for a flagged impact row, and it is checked before the claim. A flagged row that is not impact is `false_positive` and is not also `fail_flat`. Quiet `checkout_cpu` at 0.009 is `false_positive`. The same 0.009 on an impact bin (for example deadlock user 5xx) is `fail_flat`.

`store_disk_used_frac` in this table is the scraped gauge: last write Prometheus happened to see, `max()` over 5-second scrapes. The `disk` tag uses sidecar `disk_read_s_max` only. The two are allowed to disagree. A firing slot the scrape missed leaves the gauge on the floor, so a flagged impact row is `fail_flat` even though the sidecar would have supported the name. A gauge that clears 0.05 while the sidecar max stays under 0.10 does not set `disk`; on an impact row that name is then `fail_wrong` unless the flat check already fired, and on a quiet row it is `false_positive`.

**One outcome per bin per fit:**

| Scored row | Impact | Outcome |
|---|---|---|
| absent | yes | `lost_impact` |
| absent | no | `lost_quiet` |
| gap | either | `lost_gap` |
| present, not flagged | yes | `miss` |
| present, not flagged | no | `true_negative` |
| present, flagged | no | `false_positive` |
| present, flagged | yes | `fail_flat`, else `fail_ambiguous`, else `fail_wrong`, else `hit` |

`false_positive` does not also increment a name-failure counter and does not become `fail_flat`. Return column `smear` is a bool. It is true only when the outcome is `false_positive` and another judged bin whose `t` is within 60 seconds is impact. It does not change the outcome. Every other outcome sets `smear` false. `lost_*` is the method losing the bin, including `dropna`, a join miss, or a collector gap. It is not `true_negative` and not `hit`.

The two fits are judged separately on the same bins. A user-fit `hit` on `user_401_ratio` and a morning-fit `hit` on `auth_refresh_failures` can both stand. A user-fit `fail_ambiguous` on `user_5xx_ratio` with a morning-fit `hit` on `store_lock_wait` is the comparison lesson 2 could not make inside one mixed window.

### Harness command

New module `src/sre_pca/chaos_judge.py`, entry point `sre-chaos-judge`. It does not fit PCA and does not call `core.fit_pca`.

```text
uv run sre-chaos-judge --run latest \
  --user-dir reports/module4-chaos-user \
  --morning-dir reports/module4-chaos \
  --reports-dir reports/module4-chaos-judge
```

It reads the manifest, the JSONL path on `entropy.bins`, and each fit's `scores.csv` plus `summary.json` (`baseline_rule`, `features`, `run_id` only as identity). `scores.csv` is `scores.join(faults)` and has no raw descriptors (`cli.main` does not write them). The live CLI therefore calls `prom.fetch_metrics` and `core.preprocess` again with that fit's feature set and the manifest window, and aligns to the scored index. Tests never hit that path; they pass `raw` in memory. Do not add a `metrics.csv` to every `sre-pca` run to save the refetch. Module 1–3 report bytes stay as they are.

If `summary.json` `features` is not `morning-user` or `morning` respectively, the judge exits with an error. In particular it refuses `--features app`. If `baseline_rule` is not `first_fraction`, it prints a warning and still judges. Someone passed `--baseline-minutes` or `--train-chapters`. The warning is the misuse signal; the fitter is not re-run.

Printed table, one row per judged bin, times through `runs.local_iso`. `local_iso` formats `astimezone()` of the computer running the command. The author's computer is Central (UTC−6). The lesson page says "local time on this computer" and does not hard-code an offset. The run id and the JSON stay UTC. When `smear` is true the morning or user cell says so; it is not a separate outcome.

```text
local time                  impact                 user fit                          morning fit
2026-12-01T12:00:15-06:00   404                    miss                              miss
2026-12-01T12:00:30-06:00   5xx deadlock+files     fail_ambiguous user_5xx_ratio    hit store_lock_wait
2026-12-01T12:00:45-06:00   (none)                 true_negative                     false_positive checkout_cpu smear
```

Then the counts for each fit: `hit`, `fail_ambiguous`, `fail_flat`, `fail_wrong`, `miss`, `false_positive`, `true_negative`, `lost_impact`, `lost_quiet`, `lost_gap`. Then this seed's widths, one integer per stream, so the operator can see the law after the fact. The lesson page does not preview those integers and does not say what fraction will flag.

`reports/module4-chaos-judge/judgment.json` stores the same rows, the `smear` column, and the counts. Extra keys a later fitter might add to `summary.json` are ignored. No golden judgment of a live run is checked in. The schema both the services and the CLI match is `tests/fixtures/chaos_bin_v1.json`.

### Lesson page

New file `docs/modules/04-morning/lesson-4-sort-chaos.md`, voice matched to lesson 2: commands, units, a short first observation, the method-guide link `../01-one-service/en-US/pca-method.md#find-the-explanation-you-need`. No flagged fraction, no k, no variance, no "the score will name". No `<details>` block of measured comparisons, because this design is before any chaos run. A `<details>` block that only defines vocabulary (what a draw is, what the judge's words mean) is allowed. Recorded comparisons, if a run is written up later, go behind `<details>` and are out of this design.

`docs/modules/04-morning/README.md` gains one table row and a done-when. `scenario.py`'s module docstring, `main`'s `--profile` choices, the banner, and the analyze hint gain the profile. `scripts/lab.ps1` and `scripts/lab.sh` help lines that list morning profiles gain `morning-chaos`. Those help lines are comments the operator reads; they are not a new flag parser. `lab.ps1 scenario` already forwards `@Rest` to `sre-scenario`.

Draft page the implementer can paste:

```markdown
# Module 4, bonus: how do we sort chaos

This is the bonus lesson of [Module 4](README.md). Do it after lesson 3. The question is not which rectangle was on. There is no rectangle. The question is which 15-second bins hurt a catalog or checkout caller, and whether the fit you already have can name a mechanism that was able to do that.

The pipeline stays on for the whole hour. Each armed publish attempt, worker loop, store slot, files attempt, and auth cycle draws on its own. A request whose token is still fresh does not draw. The batch interval is the job clock, not a draw. The draw is not a rate you can read off a chapter. The fault timeline on **SRE PCA Lab - Morning** stays empty. An empty timeline is not a healthy hour.

This page does not ask you to guess the root cause. You run one sample. The judge compares the two fits to a record the score is not given.

## 1. Load, then the scenario

The load is 90 minutes, and the scenario is 60 minutes. Start the scenario as soon as the load command returns. A long quiet gap at the front changes which rows get trained on, and the lesson does not want that gap.

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning.js"
.\scripts\lab.ps1 load-bg 90m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-chaos
```

```bash
LOAD_SCRIPT=/scripts/load-morning.js ./scripts/lab.sh load-bg 90m 20
./scripts/lab.sh scenario --profile morning-chaos
```

The scenario prints a UTC run id and a seed. Copy both. Grafana's clock is the local time on this computer.

| Clock | Length | What to record |
|---|---|---|
| 0:00 | 60 min | One local timestamp, one series, one measurement, with units. |
| 1:00 | | done |

## 2. First pass: observe and ask

Write the run id. From the Morning board, write one local timestamp and one raw measurement. User status ratios are fractions of requests. User latency is seconds. Queue depth is messages. Dead letters are a rate per second. Lock wait and pool wait are seconds. Disk fill is a fraction from 0 to 1. Auth refresh failures are failures per second.

You do not have to name a mechanism. "I don't know yet" is a finished first pass.

### Choose help for your question

Use the [method guide](../01-one-service/en-US/pca-method.md#find-the-explanation-you-need) when you want to check an idea about the score.

<details>
<summary>What the draws are, and what the judge will count</summary>

A user is hurt only on catalog or checkout: a 5xx, a 401, a 404, a 429, or latency at the 0.25 second scale. A throttled publish that a retry then accepts is not that. A poison on a key the latest read never asks for is not that. A disk pause of a few milliseconds is not that. A lock on the sync change log does not exist; sync does not take the deadlock path.

The judge reads a sidecar under `reports/runs/`, which is not one of the fit's series. For each 15-second bin it says whether the user was hurt, whether each fit flagged the bin, and whether the named series was able to cause that hurt. Two mechanisms on one symptom series is `fail_ambiguous`. A series that did not clear its floor on an impact bin is `fail_flat`. A flagged quiet bin is `false_positive`. A bin the fit dropped is `lost_impact` or `lost_quiet`. A collector gap is `lost_gap`. None of those is a pass.

</details>

## 3. Fit the same window twice

This is two fits of one run, not the second pass. Do not pass `--features app`. Do not pass `--train-chapters` or `--baseline-minutes`.

```powershell
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-chaos-user
.\scripts\lab.ps1 analyze --source prometheus --run latest --features morning --reports-dir reports/module4-chaos
uv run sre-chaos-judge --run latest --user-dir reports/module4-chaos-user --morning-dir reports/module4-chaos --reports-dir reports/module4-chaos-judge
```

```bash
./scripts/lab.sh analyze --source prometheus --run latest --features morning-user --reports-dir reports/module4-chaos-user
./scripts/lab.sh analyze --source prometheus --run latest --features morning --reports-dir reports/module4-chaos
uv run sre-chaos-judge --run latest --user-dir reports/module4-chaos-user --morning-dir reports/module4-chaos --reports-dir reports/module4-chaos-judge
```

`baseline_rule` on both summaries should be `first_fraction`. The training rows are the front of the Prometheus window, which includes healthy traffic from before the draws were armed. The judge scores a bin when `t + 15 s > armed_at` and `t < scenario.end`. The first bucket can be labeled up to 15 s before arm and is still scored. A bucket that ends at or before arm is not. The fit may have trained on the prefix. That is the test, not a mis-configuration.

## 4. Second pass: read the judge

Use the same run and the same timestamp.

Find that time in the judge's table. Say which outcome the user fit gave it, and which outcome the morning fit gave it. Use the strings the judge prints: `hit`, `fail_ambiguous`, `fail_flat`, `fail_wrong`, `miss`, `false_positive`, `true_negative`, `lost_impact`, `lost_quiet`, and `lost_gap`. One sentence on what the wider fit could separate at that minute, and what it could not. Then stop.

Stop the load when you are done with this run.

```powershell
.\scripts\lab.ps1 load-stop
```

```bash
./scripts/lab.sh load-stop
```

Leave the morning stack up only if you still want the other lessons. The scenario's reset turns the draws off.
```

README done-when, same tone as the other three:

- You started the scenario as soon as the load returned, and you kept the UTC run id.
- Both fits are `morning-user` and `morning`. Neither is `app`. Neither used `--train-chapters` or `--baseline-minutes`.
- You can point to one local bin and say each fit's outcome with the printed string (`hit`, `fail_ambiguous`, `fail_flat`, `fail_wrong`, `miss`, `false_positive`, `true_negative`, `lost_impact`, `lost_quiet`, `lost_gap`).
- You did not need the fault timeline to be painted on for that bin.

A missed flag can be the result the hour was for.

### Tests

`tests/test_chaos_engine.py` and `tests/test_chaos_judge.py` follow `tests/test_morning.py`: pytest, `tmp_path`, a fake clock, no Docker, no marker that would exclude them from the default `addopts` (`-m 'not short_run and not dependencies_smoke'`). They do not import service `main.py` modules, because those import FastAPI and the host `uv` env does not install it.

Engine tests, pinned seeds `1` and `2`. These tests do not assert a judge outcome.

- `fires` and `disk_fraction` are pure. Same arguments, same result, called twice.
- `width(seed, stream)` is an integer in `4..12` for every stream and for both seeds.
- There exist an `n` in `1..256` and a stream where seed `1` and seed `2` disagree. The test searches; it does not hard-code the bit.
- `n=0` raises. A non-firing disk fraction is `0`. A firing fraction is in `(0, 1]` and equals `(byte + 1) / 256` for the magnitude byte of that same word. One literal is enough: seed `1`, stream id `1`, `n=22`, word `0x732f850a885d2cc0`, fraction `205/256`. Do not add a test that the old `1/255` map was biased.
- Seed `1`, stream id `1`, `n=1`: the test contains the word `0xd11f5a75f7215b2a`, width `4`, low nibble `0xA`, and asserts `fires` is false. The expected bit is the literal in the test, not the result of calling `fires` to build the expected value. The same style asserts `n=22` fires.
- For every stream of seeds `1` and `2` where `expected = 4096 * 2**(-width)` is at least 32, over `n = 1..4096`, `abs(observed - expected) <= 4 * sqrt(expected * (1 - p))` with `p = 2**(-width)`. Do not assert `observed == 4096 >> width`. Seed `1`, stream `1`, width `4` fires 237 times, not 256. That gap is inside the tolerance (`4 * sqrt(256 * 15/16)` is about 62) and is still a failed exact-mask test. Seed `1`, stream `3`, width `12` fires 0 times against an expectation of 1; that stream is under the 32 cutoff and is not an equality check either.
- `decide_files` precedence is 500, then 429, then 404, then `None`.
- `new_seed` is not called by these tests. A separate test checks that `format(seed, "016x")` round-trips a known integer, including `0`.

Scenario tests in `tests/test_chaos_scenario.py`, using the fake `set_fault` and fake `arm_entropy` / `collect` already patterned on `_run` in `test_morning.py`. `run_scenario(..., entropy_seed=1, arm_entropy=fake, collect=fake)`:

- Chapter list is `["chaos"]`, 60 minutes, role `unlabeled`, `regime_hold` true, `regimes == PIPELINE`, `faults == ()`, `pulses == ()`.
- Events are exactly the list in Profile and clock, with seed `0000000000000001`.
- `baseline_end` is `None`. No event matches the `ON` predicate in `record_event`.
- `set_fault` saw `("reset", None)`, `("pipeline", "on")`, `("reset", None)`, and did not see `worker_ack`, `poison`, `queue_throttle`, `deadlock`, `disk`, `files_errors`, `files_throttle`, or `auth_refresh`.
- `arm_entropy` was called once with seed `1`, after the first reset and before `pipeline`.
- Profiles `morning`, `morning-hops`, and `morning-open` do not call `arm_entropy`. Existing `test_morning.py` assertions on those profiles still hold.
- Earlier profiles stay disjoint from morning kinds, as `test_earlier_profiles_do_not_call_morning_kinds` already checks. The new profile is not added to `EARLIER`.

Judge tests build a 4-row synthetic frame. They do not load `scores.csv` from `reports/` and they do not mention lesson 1 or 2 contributor counts as expected live output.

| Case | Expect |
|---|---|
| `tests/fixtures/chaos_bin_v1.json`, flagged `user_5xx_ratio` at 0.20 | `hit`. Catalog user 500 is 2, store read 500 is 2, no second 5xx explainer, slow histogram mass 1/140 so latency is false. Splitting the file by the owner table and calling `merge_owner_payloads` returns the same object |
| Impact, deadlock read-500 and checkout final 502, flagged `user_5xx_ratio` | `fail_ambiguous` |
| Same bin, flagged `store_lock_wait` at 0.28 s | `hit` |
| Same bin, flagged `sync_error_ratio` at 0.4, `files_upsert["gave_up"] >= 1` | `hit` |
| Checkout final 502, `files_upsert["500"]` 0 and `gave_up` 0, flagged `sync_error_ratio` | `fail_wrong` |
| Impact (deadlock user 5xx), flagged `checkout_cpu` at 0.009 | `fail_flat` |
| Quiet bin, flagged `checkout_cpu` at 0.009 | `false_positive`, `smear` false when no impact bin is within 60 s |
| Quiet bin within 60 s of an impact bin, flagged | `false_positive`, `smear` true |
| Impact bin timestamp absent from `scores.index` | `lost_impact` |
| Quiet bin, flagged `user_req_rate` | `false_positive` |
| Quiet bin, not flagged | `true_negative` |
| `publish.throttle` high, `absorbed` equals throttle, all user status 200, not flagged | `true_negative` |
| `poison_nack` high, `latest_404` 0, all user 200, not flagged | `true_negative`. No poison tag |
| `latest_404` 3, `dlq` 0, `skips` 0, depth 0, flagged `dlq_rate` | `fail_wrong` |
| `latest_404` 3 and checkout files 404, flagged `user_404_ratio` | `fail_ambiguous` |
| `latest_404` 3, `skips` 5, depth 40, deadlock also explains a present symptom, flagged `queue_depth` at 40 | `fail_ambiguous` |
| `gap: ["catalog"]`, other owners would have been impact | `lost_gap`. The missing owner is not zero-filled into a `true_negative` |
| 401s with `refresh_fail` 1, flagged `user_401_ratio` at 0.5 | `hit` |
| Next bin, 15 s later: user 401s, `refresh_fail` 0, `issue_fail` 0, flagged `user_401_ratio` at 0.5 | `hit`. The tag is `status_401` alone. The hold did not call auth |
| Same next bin, flagged `auth_refresh_failures` at 0.02 | `hit`. `rate()[1m]` can still clear 0.01/s after the mint bin. The hop uses the same tag |
| Mint bin (`refresh_fail` 1), flagged `auth_refresh_failures` at 0.02 | `hit` (above the 0.01/s floor; a single failure's `rate()[1m]` is about 0.017) |
| Mint bin, flagged `auth_refresh_failures` at 0.005 | `fail_flat` |
| Deadlock read-500, latency set, `pool_wait_s_max` 0.02, no 503, flagged `user_lat_p95` | `hit`. Only deadlock explains latency |
| Same bin, flagged `store_pool_wait` at 0.02 | `fail_wrong`. 0.02 s is above the scrape floor and below the 0.25 s latency bar, so `pool` is not set |
| `t = armed_at - 10 s`, deadlock user 5xx, flagged `user_5xx_ratio` at 0.20 | `hit`. `t + 15 s > armed_at`, so the first epoch bucket is in scope |
| `t + 15 s <= armed_at` | not judged. No outcome row |
| Pooled slow fraction 0.10, `n >= 20`, `disk_read_s_max` 0.02, no other latency explainer, gauge above 0.05, flagged `store_disk_used_frac` | `fail_wrong` |
| All histogram mass in `(0.1, 0.25]`, `n >= 20`, no error status | not latency, not impact (`true_negative` if unflagged) |
| `user_n` total 10, one request in the 0.5 s cell, no error status | not impact (`true_negative` if unflagged) |
| Store read 503 and `pool_wait_s_max` 1.2, latency set, no other 5xx explainer, flagged `user_5xx_ratio` | `hit`. One `pool` tag, not a second latency tag |
| Two scored rows at equal distance inside `tolerance_s`; the earlier bin `t` takes the row | the later in-scope bin is `lost_*` if nothing else pairs to it |

A text-level contract test reads each morning `main.py` and asserts it contains `"/fault/entropy"` and `"/entropy/bins"`, and that `deadlock_rate`, `throttle_rate`, `poison_rate`, `refresh_fail`, and the files one-roll path are still present so the disarmed branch cannot be deleted silently. Catalog and checkout must skip paths starting with `/entropy` in the same middleware predicate that skips `/fault`. The nine mains must not register a `prometheus_client` `Counter`, `Gauge`, `Histogram`, or `Summary` whose name contains `entropy`. That is as far as the host env can see into the services. `tests/test_chaos_scenario.py` stubs `call_at` to raise `SystemExit` on the third entropy base and asserts disarm was attempted on all nine and that the exception reaching the test is `RuntimeError`, not `SystemExit`.

### Stack and image wiring

Compose project remains `sre-pca-lab`. `up-morning` / `down-morning` stay `docker-compose.yml` plus `docker-compose.morning.yml` and `prometheus.morning.yml`. No new service. The nine Dockerfiles today `COPY main.py` from context `./services/<name>`, which cannot see `src/sre_pca/entropy.py`. Change only those nine `build:` keys:

```yaml
auth:
  build:
    context: .
    dockerfile: services/auth/Dockerfile
```

Dockerfile, dependencies unchanged (`fastapi` is already in each service `requirements.txt`; the lab image has it, the host `uv` env does not):

```dockerfile
COPY services/auth/requirements.txt requirements.txt
RUN pip install -r requirements.txt
COPY src/sre_pca/entropy.py entropy_draw.py
COPY services/auth/main.py main.py
```

Add `.dockerignore` excluding `.git`, `reports`, `**/__pycache__`, `notebooks`, and `docs`, so a root context does not ship run artifacts into the daemon. Do not change `app/Dockerfile`, `services/db`, or `services/external`.

Uvicorn stays `--workers 1`. A second worker would split the counter and the seed. `restart: unless-stopped` can still wipe in-memory entropy if a container dies mid-hour. The collector treats `entropy_on: false` after arm as a gap for the rest of the run. It does not re-arm: the counter `n` is gone, and reusing `n` would repeat words. Severity is medium and accepted.

`describe_fault` does not grow an `entropy` kind. Arming nine bases through `target_for` would hit one URL. `fault.arm_entropy` is a separate function. `sre-fault entropy` is not a lesson command.

## API / Interface Changes

### Scenario

`--profile` choices gain `morning-chaos`. Optional `--seed` is a hex string or a decimal integer; omitted means `os.urandom`. Minute flags still apply only to the default profile, same warning as the other named profiles.

`run_scenario` gains keyword-only `entropy_seed: int | None = None`, `arm_entropy: Callable | None = None`, and `collect: Callable | None = None`. They stay keyword-only so `tests/test_morning.py` `_run`, which calls `run_scenario(baseline_min=..., fault_min=..., gap_min=..., runs_dir=..., sleep=..., now=..., set_fault=..., profile=...)`, does not shift. Profiles other than `morning-chaos` never call `arm_entropy` or `collect`.

When `arm_entropy` is `None`, `_run_chaos` calls `fault.arm_entropy`. When `collect` is `None`, PR 4 calls a no-op and PR 5 calls the real collector. Passing either argument replaces that default, which is how the fake-clock test injects spies and never opens a socket. The no-op does not start a thread. The spy test asserts `collect` was invoked once around the sleep.

Analyze hints printed at the end of `morning-chaos`:

PR 4 prints only the two fit lines. `sre-chaos-judge` does not exist yet, and the hint must not name it.

```text
uv run sre-pca --run <id> --features morning-user --reports-dir reports/module4-chaos-user
uv run sre-pca --run <id> --features morning --reports-dir reports/module4-chaos
```

PR 5 adds the third line. The lesson page in PR 6 prints all three.

```text
uv run sre-chaos-judge --run <id> --user-dir reports/module4-chaos-user --morning-dir reports/module4-chaos --reports-dir reports/module4-chaos-judge
```

### HTTP, armed services

`POST /fault/entropy?seed=<u64>&on=<bool>`

- `on=true` stores the seed, zeros stream counters, sets `entropy_on`.
- `on=false` clears it.
- Response: `{"entropy_on": true, "seed": "<hex>"}`.

`GET /entropy/bins?since=<unix>&close=0|1`

- `close` defaults to `0`. JSON list of that process's closed bins with `t >= since`. The open bucket is omitted. The call does not delete.
- `close=1` appends the open bucket when its `t` is not already closed, opens the next epoch bucket, then returns the same filtered list. A second `close=1` does not duplicate `t`.
- A process omits fields it does not own. HTTP failure of an owner is a gap. A successful owner that omits an owned field is a gap. Zeros mean the owner answered and the count was zero. See Bin owners.

`GET /fault` adds `entropy_on` and, when on, `seed`. Existing keys stay.

`POST /fault/reset` disarms entropy and then does what it already does (`ack_on = True`, rates 0, `refresh_fail = False`, pipeline off on batch).

### Judge

```python
def corroborate(
    scores: pd.DataFrame,
    raw: pd.DataFrame,
    bins: pd.DataFrame,
    *,
    tolerance_s: float = 0.0,
) -> pd.DataFrame:
    """One row per sidecar bin. Does not fit PCA and does not read Prometheus."""
```

`scores` columns used: `anomaly`, `top_contributor`. `raw` columns are the feature-set names. `bins` is the merged JSONL as a frame indexed by UTC `t`. Return columns: `t`, `impact`, `symptoms`, `tags`, `outcome`, `top_contributor`, `raw_value`, `smear`. There is no `name_note`. `smear` is bool, true only on a `false_positive` whose neighbor within 60 seconds is impact.

```python
def arm_entropy(seed: int, *, bases: list[str], call_at) -> None:
    """POST /fault/entropy on every base, then GET /fault.

    call_at raises SystemExit on HTTP failure. Catch it, POST on=false
    to all nine (swallow SystemExit), then raise RuntimeError chained
    from that SystemExit. Do not raise before the disarms.
    """
```

`bases` is the nine-URL list, not today's six-URL `morning_bases()`. The test passes a stub that raises `SystemExit` on the third base.

`pyproject.toml` script:

```toml
sre-chaos-judge = "sre_pca.chaos_judge:main"
```

### Unchanged interfaces

`choose_baseline`, `record_event`'s `ON` predicate, `FEATURE_SETS`, `FAULT_QUERY`, `core.score`, `core.preprocess`, `split_names`, notebook `notebook_query_plan` for an empty run id, k6 options, Grafana uid `sre-pca-lab-morning`.

## Data Model Changes

No Prometheus schema change and no migration. In-memory service state gains `entropy_on`, `seed`, and per-stream counters, all cleared by reset. The on-disk additions are gitignored:

| File | Writer | Reader |
|---|---|---|
| `reports/runs/<run_id>.json` field `entropy` | `sre-scenario` | judge, a human |
| `reports/runs/<run_id>.entropy.jsonl` | scenario collector | judge |

`summary.json` is not extended. Chapter plan for this profile is one object: name `chaos`, role `unlabeled`, `regime_hold` true, empty faults and pulses, regime `pipeline=on`. `chapter_report` will emit one chapter covering the hour. The lesson does not use that chapter's flagged fraction as the result. The judge does not use it either.

Retention is the Prometheus TSDB setting already in the morning override (15 days) plus whatever the operator keeps under `reports/`. The JSONL is small enough to keep next to the manifest.

## Alternatives Considered

### How the faults are drawn

**(a) Irregular random-timed waves from the scenario process.** The scenario would sleep a random duration and `POST` the existing `/fault/*` endpoints (`queue_throttle`, `poison`, `deadlock`, `disk`, `files_errors`, `files_throttle`, `auth_refresh`, `worker_ack`). This is still a wave. Inside each interval every transaction shares one posted rate, which is what `morning_open_chapters` already does with worse punctuation. The start and stop are `fault … ON` / off events, so `baseline_end` becomes the first random edge and the training window is "before the first rectangle," a clock the operator did not mean to publish. Rejected.

**(b) Per-attempt draws inside each service from a shared seed.** Selected. The word is consumed where the mechanism already lives (`queue.publish`, `worker._once`, `store._in_slot`, `files._maybe_fail`, `auth._mint`). No new datastore. The scenario posts the seed once and does not post a rate. Conditional on the seed, each stream is i.i.d. Bernoulli with constant `p = 2**(-width)`, and SplitMix64 is not exactly uniform on a 4096-long progression. An operator who copies the seed can write the widths down. That property is shared with (c). What (b) does that (c) does not: nothing posts a rate, nothing emits `ON`, a retry consumes a new word, auth does not stay failed for the chapter, and the seed is not a Prometheus label. It is not a draw on every user request. A fresh token skips auth. The 0.05 s batch sleep is not a draw. `pull_skip` is one word per worker loop, including an empty loop, and the skip does not stick.

**(c) One stationary Bernoulli rate per mechanism for the whole run.** Draw six rates at start, `POST` them, leave them. Expectation is a constant a reader can write down as soon as they see the manifest, and the implementation is lesson 3 with the numbers randomized once. Predictable in expectation: each bin has the same expected impact probability, and the only non-stationarity is whatever the queue integrates. Rejected as the mechanism, even though (b)'s marginal coin is also constant given the seed. The difference that matters is operational. (c) is a rectangular field and an `ON` event. (b) is a new word per attempt, including the two retries, and it does not open the baseline.

What (b) does **not** buy: freedom from a sparsity prior. A fair coin on deadlock (one bit of the word, p = 1/2) is more "pure" and makes the lab unusable as a sort, because the pool and the 0.30 s hold turn the hour into one outage. The prior is the width rule, documented and tested, not a table of 0.08 and 0.02.

### Where the seed lives

| Location | Result |
|---|---|
| Each service calls `os.urandom` itself | Live runs differ, but a test cannot replay `fires`, and the manifest cannot say which law ran. Rejected. |
| Seed only in a Grafana annotation | Lost on a dashboard edit, and this lesson must not restart or reprovision Grafana to store it. Rejected. |
| Seed on the manifest and copied to the nine processes at arm | Selected. Tests replay the function. The JSONL is the live realization. Prometheus never sees the seed. |

### How an ambiguous `top_contributor` is judged

| Rule | Result |
|---|---|
| Any `user_*` name is an automatic fail | `user_401_ratio` fails on a bin where auth is the only possible cause and the hop agrees. Too harsh, and it throws away a real corroboration. Rejected. |
| `user_5xx_ratio` passes whenever any 5xx tag fired | The known lesson 2 failure (one name for deadlock and files) would pass the bonus. Rejected. |
| One mechanism tag per cause. A symptom name passes only when exactly one mechanism explains that symptom. A hop passes when its mechanism explains a present symptom, even if another mechanism is also present. `queue_depth` stays ambiguous when deadlock also explains a present symptom. `fail_flat` overrides the claim only on a flagged impact row | Selected. |

`sync_error_ratio` does not corroborate a files **read** failure that left upserts healthy. The other way — letting the upsert series stand in for the read — recreates lesson 2's coupling inside the judge and hides the gap.

### Baseline shapes that were rejected

- A 15-minute healthy opening with draws off, then draws on. That is a clock, and the first `ON` would make `baseline_rule=manifest`. The user forbade it. It would also train the model on the quiet morning and make the lesson a fifth rectangle detector.
- Emit `regime pipeline=on ON` at scenario start. `baseline_bounds` returns `[load.start, ON - 2 min)`. That mask stays `manifest` once it contains 20 samples. At a 15 s step, 20 samples are 300 s, so the lead-in that fills the mask is about 7 minutes before the `ON` stamp (the 2-minute margin plus those samples), not about 2 minutes. A 6-minute lead-in still falls through. An 8-minute lead-in stays `manifest` and trains on the healthy load. `preprocess` dropping the `rate()[1m]` warmup makes that longer. Rejected. Do not emit a dummy `ON` in the hope that the 20-row check erases it.
- `--train-chapters chaos`. The only chapter is the whole hour, fault rows are not in the frame, and the threshold becomes the 0.99 quantile of the entire run. Almost nothing flags, including real bins. Rejected.
- Teach PCA the sidecar labels. Circular. Forbidden.

## Security & Privacy Considerations

The morning fault plane is the same as today: unauthenticated HTTP on the published localhost ports (`8020`–`8028`). Anyone who can already `POST /fault/deadlock` can `POST /fault/entropy`. Arming is not a new trust boundary. The seed is not a credential; it is ground truth for a local lab. It must not appear as a Prometheus label or as a query in `MORNING_*_QUERIES`.

Bins must not contain token strings, `secrets.token_hex` values, request ids that are raw payloads, or the body of a store row. Counts and durations only. There is no personal data in this stack. The nine processes are FastAPI mocks, not Kafka, Rabbit, or Postgres.

`reports/` is gitignored. A judgment file is the same kind of local artifact as `summary.json`. Do not add a path that writes the JSONL under `docs/` or into the Grafana provisioner.

`set_fault("reset")` on interrupt clears entropy even if the scenario is killed with Ctrl+C, matching the existing "Ctrl+C resets faults" contract. A `kill -9` of the scenario process does not. The operator recovery is `uv run sre-fault reset`, which already calls `_reset_morning`, extended to the three extra bases. Document that in the lesson's reset sentence, not as a new command.

Container restart mid-run drops the seed from RAM. The manifest still has it. The collector records a gap instead of silently scoring a healthy tail as "the model missed chaos."

## Observability

Existing Morning panels are the operator's view: user request rate, user status ratios, user latency p95, user in-flight (the panel is the raw gauge; the fit's `user_inflight` is a 1-minute average, and the lesson should keep saying so if it mentions that series), app CPU, pipeline on, queue depth, dead-letter rate, store waits and disk, sync, auth refresh failures, publish attempts. Pipeline-on stays 1 because `morning_regime{name="pipeline"}` is the regime gauge, not `morning_fault_active`. Injected faults stays empty. That split is the thing to point at during the first pass.

No new dashboard JSON. File provisioning would still reload only on a Grafana restart or a provisioner scan; this design does not depend on either. Do not add an impact annotation to the board. That would paint the answer on the wall the fit is being graded against.

Scenario stdout already timestamps with `runs.local_iso` (`astimezone()`, not a hard-coded offset). Add the entropy line there. Do not log per draw. At 20/s a draw log is noise and a second copy of data the JSONL already aggregates. Collector polls are not user RED: catalog and checkout skip `/entropy` the same way they skip `/fault`. Bin histograms are process dicts. `store_disk_used_frac` stays the existing gauge; the judge's disk tag uses `disk_read_s_max`, and the floor table says the gauge may disagree.

The judge is the alert. There is no paging threshold and no promised flagged fraction. A non-zero `lost_gap` count means the sidecar is incomplete; the operator reruns rather than interpreting the hits.

`auth_refresh_total`, `queue_dlq_total`, `queue_depth`, `store_lock_wait_seconds`, `store_pool_wait_seconds`, `store_disk_used_frac`, and `sync_requests_total` stay the hop measurements they already are. Entropy does not add a parallel metric with the same name.

## Rollout Plan

The feature flag is `entropy_on`, default false, set only by `morning-chaos`. Shipping the service change without running the profile leaves lessons 1–3 on the disarmed branch.

1. Land the pure engine and its tests. Fire counts use the binomial tolerance and the two literals, not `4096 >> width`. No image rebuild.
2. Land the pure judge, `merge_owner_payloads`, and `tests/fixtures/chaos_bin_v1.json`. No image rebuild. This is the schema PR 3 and PR 5 match.
3. Land service branches, Docker `COPY`, and `.dockerignore`. `up-morning` already builds (`docker-compose.morning.yml` via `lab.ps1 up-morning`). Operators who skip a rebuild keep old images; `arm_entropy` then sees HTTP 404, disarms all nine, and the scenario exits before the hour starts. It must not fall back to posted rates, and it must not die as `SystemExit`.
4. Land the profile, `arm_entropy`, the nine-base reset list, and the manifest field. `collect` defaults to a no-op. No collector thread. Analyze hints are the two `sre-pca` lines only. Tests use the fake clock.
5. Land the collector thread in place of that no-op, the `sre-chaos-judge` script, and the third analyze hint. The CLI test splits `tests/fixtures/chaos_bin_v1.json` by owner and merges it back. Not a live Prometheus query.
6. Land the lesson page, the README row, and the help-text profile name. The page prints all three commands and the outcome strings.

Rollback at any step is "do not pass `--profile morning-chaos`." If step 3 is bad, `up-morning` again from the previous image, or revert the nine Dockerfiles. Reset clears armed state. No Grafana rollback because Grafana is unchanged. No feature-flag service.

Do not block steps 1–6 on a 60-minute live run. A later human run is what would put numbers behind `<details>`, and it is outside this design.

## Risks

| Severity | Risk | Mitigation |
|---|---|---|
| High (for the fit), intended | The training mask mixes the healthy prefix with chaos. Steady impact looks normal. Many bins will be `miss`. | Do not retune and do not rewrite the mask. The judge keeps a bin when `t + 15 s > armed_at` and `t < scenario.end`, including one labeled up to 15 s before `armed_at`, and counts misses. A bucket that ends at or before `armed_at` is not judged. The page says the fit may have trained on the prefix. |
| High if the gate is left out | A failed auth refresh that does not move `next_auth_draw` retries on every user request. At width 12, `p = 1/4096`, recovery is thousands of 401s and can pin the hour. | The cycle gate is part of the design: one word per cycle, then 8 s of 401s on that process only. With the gate the severity is medium. The 8 s window is still not one word per user request. The other two clients are independent. |
| Medium | `rate()[1m]` flags a quiet neighbor of a bad bin. | Outcome stays `false_positive`. Column `smear` is true when an impact bin is within 60 s. It is not optional and it does not change the outcome. Do not dilate the label the way `evaluate(..., lag_samples=4)` does. |
| Medium | `pull_skip` is one loop, including empty loops, and does not stick. It will not rebuild lesson 1's depth of about 5900. | Record `skips`. Not impact unless the user feels them. Do not raise the rate and do not hold `ack_on` false. A mild width is a valid different result. |
| Medium | Disk sleep is at most 0.15 s, under the 0.25 s bar, so disk-only bins are not impact. The Prometheus gauge is the last scraped write, not `disk_read_s_max`. | The disk tag uses the sidecar. The floor on the gauge is allowed to disagree, including `fail_flat` when the scrape missed the slot. Intended stress, not a missing feature. |
| Medium | Files-read 5xx with healthy upserts has no hop series. `sync_error_ratio` must not be graded as if it saw the read. | Upsert gate on that name. Do not add a Prometheus series. |
| Medium | Container restart clears RAM state. | Collector gap. No silent re-arm. |
| Medium | Root Docker context ships a large tree and slows `up-morning`. | `.dockerignore` for `.git`, `reports`, `notebooks`, `docs`, caches. |
| Low | Join tolerance 7.5 s pairs the wrong bin. | Tests use tolerance 0. Live tolerance is half a step and one-to-one. |
| Low | `checkout_cpu` and other flat residuals win `idxmax` again. | Floor table. `fail_flat` only on a flagged impact row. A quiet flag at 0.009 is `false_positive`. |
| Low | Host tests cannot import FastAPI mains. | Decision functions live in `entropy.py`. Service files are checked as text. |
| Low | A reader computes widths from the seed and "knows the rates." | The rates are not the bin outcomes. The score still does not receive the sidecar. The page does not print the widths. |

## Open Questions

Nothing below is left for an implementer to invent. Each item names the section that specifies it.

- Auth cycle. Per-transaction behavior, `_authorized`. `next_auth_draw` starts at `0.0`, next to `token_exp`. One word per refresh cycle per client process (catalog, checkout, and sync are separate). A fresh token does not call auth. A failure sets `next_auth_draw = now + AUTH_TTL_S` (default 8 s) and later requests 401 until then, with no new word. The `auth` tag is `status_401` alone. A later bin can show user 401s with `refresh_fail` 0. Do not require a same-bin mint failure, and do not add a hold-count field.
- Counter lock. `counter_lock` and `take()`, not `state_lock`, and not the disarmed pattern that rolls the coin outside the lock. `n` starts at 0; `take` increments under the lock and returns a value starting at 1; sleep is outside the lock. Deadlock and disk on one slot are two takes. `disk_fraction` reuses the disk `n` and does not allocate another. Formula is `(byte + 1) / 256`.
- Bin owners, merge, and close. Seed, manifest, and collector, including the owner table and `merge_owner_payloads`. `close=0` lists closed bins and does not delete. `close=1` promotes the open bucket once. A failed owner is `gap`, not zeros. The files process does not emit `files_upsert`. `checkout_files_final` is the user status (`"502"`, not raw files `"500"`). The normative line is `tests/fixtures/chaos_bin_v1.json` (PR 2). Dropped from the judged schema: `cursor_seq`, `store_max_seq`, `sync.cursor`, `disk_write_s_max`, `disk_changes_s_max`.
- Corroboration. Mechanism tags, not split symptom tags. `fail_flat` only on flagged impact rows. Quiet `checkout_cpu` at 0.009 is `false_positive`. `smear` is a return column. Join ties break toward the earlier `t`. Latency is the pooled raw-histogram fraction on upper edges `0.5` and above. Auth floor is `0.01/s`. `pool` explains latency only at `pool_wait_s_max >= 0.25` or a 503. The 0.01 s pool floor is the scraped series only.
- Load–scenario gap. Profile and clock. A gap over 2 minutes prints a warning and does not hard-fail. A hard fail at 2 minutes would not remove the healthy prefix that exists for any shorter gap, and the pad itself cannot be made zero. Judge scope is `t + 15 s > armed_at` and `t < scenario.end`. An `ON` falls through until the lead-in holds 20 samples, about 7 minutes at a 15 s step, not about 2.
- `arm_entropy` catches `SystemExit` from `call_at`, disarms all nine while swallowing `SystemExit`, and only then raises `RuntimeError` chained from the original `SystemExit`. PR 4 does not start the collector thread and does not print `sre-chaos-judge`. PR 5 does both.

Also closed, and not relitigated here:

- Status impact is one user-visible 401, 404, 429, or 5xx. Latency is ignored when `n < 20`.
- Width support is 4..12 inclusive, one exponent per stream per seed. The fire-count test is a tolerance, not `4096 >> width`.
- No dummy `ON`. `baseline_rule` is expected to be `first_fraction` of a window that includes a healthy prefix.
- No new PCA series for files reads.

A future lesson could add a files-read series. This one must not.

## References

- `src/sre_pca/scenario.py`: `morning_chapters`, `morning_hops_chapters`, `morning_open_chapters`, `_play_chapter`, `_play_pulses`, `PIPELINE`, `regime_hold`.
- `src/sre_pca/runs.py`: `record_event` (the `ON` predicate), `baseline_bounds`, `query_window`, `PAD` = 2 minutes, `local_iso`.
- `src/sre_pca/core.py`: `choose_baseline`, `preprocess` (coverage 0.8, `dropna(how="any")`), `fit_pca` (quantile 0.99), `score` (`top_contributor`), `evaluate` (`lag_samples` default 4, not used here), `_BASELINE_MARGIN` = 2 minutes.
- `src/sre_pca/prom.py`: `MORNING_USER_QUERIES`, `MORNING_HOP_QUERIES`, `FAULT_QUERY`. `user_inflight` uses `avg_over_time`.
- `src/sre_pca/fault.py`: `_MORNING`, `describe_fault`, `set_fault("reset")`, `_reset_morning` timeout 1.0.
- `src/sre_pca/cli.py`: `split_names`, report write, `summary.json` keys. Extra keys are ignored by readers that only check known fields; this design still does not add any.
- Services: `services/auth/main.py` `_mint`, `services/queue/main.py` `publish` and `nack` (`MAX_ATTEMPTS = 2`), `services/worker/main.py` `_once`, `services/store/main.py` `_in_slot`, `services/files/main.py` `_maybe_fail`, `services/batch/main.py` `_publish` and `_loop`, `services/catalog/main.py` `latest`, `services/checkout/main.py` `_files_read`, `services/sync/main.py` `_loop`.
- `load/load-morning.js`: constant-arrival mix, 10 s timeout, empty thresholds.
- `config/prometheus/prometheus.morning.yml`: scrape interval 5 s. PCA step stays 15 s.
- `config/grafana/dashboards/sre-pca-lab-morning.json`: uid `sre-pca-lab-morning`, Injected faults expr `max by (type) (morning_fault_active)`.
- `docs/modules/04-morning/lesson-2-three-hops.md` and `README.md` for voice and done-when shape.
- `docs/modules/01-one-service/en-US/pca-method.md` section "Find the explanation you need".
- `tests/test_morning.py` for the offline profile style. `pyproject.toml` `addopts` excludes only `short_run` and `dependencies_smoke`.
- `.gitignore`: `reports/*` with `!reports/.gitkeep`.
- `AGENTS.md`: two passes on one result. This lesson keeps a first observation (timestamp, raw measurement, units) and makes the second pass the judge, not a root-cause worksheet. A missed flag remains a valid result.

## Key Decisions

1. **Armed attempts draw a new word. The scenario does not post a rate and does not emit a wave.** Queue publish, the worker loop, a store slot, a files attempt, and an auth cycle each consume one word. The 0.05 s batch interval is not a draw. A user request with a fresh token is not a draw. `pull_skip` includes empty worker loops and does not stick. Conditional on the seed, each stream is i.i.d. Bernoulli with constant `p = 2**(-width)`. An operator who copies the seed can write the widths down. That is not a reason to pick alternative (c). (c) posts the rate, emits `ON`, and holds the failure for the chapter. (b) does none of those, retries redraw, and the seed is not a Prometheus label. A pinned seed does not determine which bins are impact.
2. **Sparsity exponents 4..12 come from the seed, one per stream.** A fair coin on deadlock collapses the pool (`LOCK_HOLD_S` 0.30 s, `POOL_SIZE` 8). The support is a constraint of this process, tested as a bound, not a table of lesson rates. Given the seed the coin is i.i.d.; the queue, cursor, token cache, and retries are not. Auth is not a 20/s Bernoulli. Healthy clients draw about once per 7 s per process. The cycle gate caps a failure at 8 s on that process. `next_auth_draw` starts at `0`. A hold can cross into the next bin with `refresh_fail` 0; the auth tag is the user 401, not a same-bin mint failure. Without the gate, width 12 is a geometric pin.
3. **The pipeline is held and no `fault … ON` / `regime … ON` is emitted.** `choose_baseline` uses `first_fraction`: the first `max(20, int(len(df) * 0.4))` rows of the preprocessed window `[load.start - 2 min, scenario.end + 2 min]`. That window includes a healthy prefix. The judge keeps a bin when `t + 15 s > armed_at` and `t < scenario.end`. The first armed bucket keeps its epoch label, which can be up to 15 s earlier, and is still judged. A bucket that ends at or before `armed_at` is not. The fit may have trained on the prefix. There is no separate healthy chapter, and there is no claim that the opening is empty. A dummy `ON` is not emitted. `baseline_bounds` starts at `load.start`. The manifest mask stays once `[load.start, ON - 2 min)` holds 20 samples, about a 7-minute lead-in at a 15 s step, not a 2-minute one. The fitter is not taught the labels.
4. **Ground truth is a 15-second JSONL sidecar under gitignored `reports/runs/`, recomputed by the judge.** It is not a PCA column, not a Prometheus scrape, and not an `impact` bit stored by the services. Status impact is one user-visible error. Latency impact is the pooled fraction of raw histogram mass on buckets whose upper edge is 0.5 s or greater, with `n >= 20`. The `(0.1, 0.25]` cell is not slow. Absorbed retries, unread poison, sub-bar disk, and sync stall on seeded `hot-1` are not impact.
5. **Tags are mechanisms. Symptom names fail when two of those mechanisms explain that symptom. Hop names can succeed while another cause is also present. `fail_flat` applies only to flagged impact rows.** One `pool` tag and one `files` tag. `pool` explains latency only when `pool_wait_s_max >= 0.25` or a read returned 503. A 10 ms acquire beside deadlock is not a second mechanism. The 0.01 s figure is only the flat floor on scraped `store_pool_wait`. `user_5xx_ratio` does not pass a bin that saw both read-deadlock and a user 502 from files. `queue_depth` does not pass when deadlock also explains a present symptom. `sync_error_ratio` needs the files tag on a present user symptom and an unabsorbed upsert failure (`files_upsert["500"]` or `gave_up`). Quiet `checkout_cpu` at 0.009 is `false_positive`. The same value on an impact bin is `fail_flat`. `smear` is a bool column, not a note. Dropped rows are losses. There is no poison tag. The auth tag is `status_401` alone.
6. **`pull_skip` is one word per worker loop, including empty loops, and it does not stick.** `ack_on` stays true. This will not rebuild lesson 1's depth of about 5900. Skips are recorded. They are impact only when the user feels them. Do not raise the rate to force a backlog.
7. **`morning_fault_active` stays 0 while entropy is armed.** The existing Morning board is enough. A quiet Injected faults panel is part of the lesson. No Grafana restart.
8. **`BATCH_INTERVAL_S` stays 0.05, load stays constant-arrival, features stay `morning-user` and `morning`.** The idle demo app is not the fit. k and the threshold stay at the CLI defaults.
9. **The seed is `os.urandom` on the manifest, pushed once to nine processes.** Tests pin the integer and replay `fires`. Live JSONL is the realization, because arrival order is not the engine. `--seed` is not on the lesson command line.
10. **Decision functions live in `src/sre_pca/entropy.py` and are copied into the image.** Service modules stay thin because host tests cannot import FastAPI. The import inside the image is lazy so a bad copy cannot take down lessons 1–3.

## PR Plan

PRs land on `module4` and stay off `main` until someone asks. Each one is reviewable without a 60-minute live run. Lessons 1–3 keep working after every merge because entropy defaults off and their profiles never arm it.

### PR 1 — Entropy engine

- Title: `Add the morning chaos draw engine`
- Files: `src/sre_pca/entropy.py`, `tests/test_chaos_engine.py`
- Depends on: none
- Description: SplitMix64 `mix`, `width`, `fires`, `disk_fraction`, `decide_files`, `new_seed`, and the `STREAMS` table. `disk_fraction` returns `(byte + 1) / 256` on the `n` the caller already took, and `0` when that word does not fire. Tests pin seeds `1` and `2`, the width bound, determinism, files precedence, the two literal words (`n=1` does not fire, `n=22` fires and the fraction is `205/256`), and the binomial tolerance. They do not assert `observed == 4096 >> width` and they do not test the old `1/255` bias. No service, scenario, or Docker change. No judge outcome.

### PR 2 — Corroboration function

- Title: `Judge morning scores against a chaos sidecar frame`
- Files: `src/sre_pca/chaos_judge.py` (pure `corroborate`, `merge_owner_payloads`, floor and claim tables; CLI can be a stub that is not wired yet), `tests/test_chaos_judge.py`, `tests/fixtures/chaos_bin_v1.json`
- Depends on: none for the pure function. If the module imports `STREAMS` only to print widths, that print waits for PR 5 so this PR stays free of PR 1.
- Description: This PR owns the normative bin schema. The fixture is one merged bin, `v: 1`, not under `reports/`, with no seed. Splitting it by the owner table and merging returns the same object. A one-row scores frame that flags `user_5xx_ratio` at `0.20` is `hit`. Implement mechanism tags, the pooled raw-histogram latency rule, `fail_flat` only on flagged impact rows, the quiet `checkout_cpu` `false_positive`, the `smear` column, and the earlier-timestamp tie break. The `auth` tag is `status_401` with no same-bin `refresh_fail`. `pool` explains latency only at `pool_wait_s_max >= 0.25` or a 503. Scope is `t + 15 s > armed_at` and `t < scenario.end`. Synthetic frames cover the table in Tests, including the hold bin, the 0.02 s pool neighbor, and the first epoch bucket. No Prometheus, no `scores.csv` from `reports/`, no contributor name taken from a live lesson.

### PR 3 — Arm the nine services

- Title: `Draw morning faults on armed attempts when entropy is armed`
- Files: `services/{auth,queue,batch,worker,store,sync,files,catalog,checkout}/main.py`, their Dockerfiles, `docker-compose.morning.yml` `build` keys, `.dockerignore`, `tests/test_chaos_sources.py` (text contracts)
- Depends on: PR 1 and PR 2. Service payloads match `tests/fixtures/chaos_bin_v1.json` and the owner table. They do not invent a second schema.
- Description: Lazy-import `entropy_draw`. Add `POST /fault/entropy`, `GET /entropy/bins` with `close=0` and `close=1`, and disarm on the existing `/fault/reset`. Per-stream `take()` under `counter_lock`. Armed branches call the engine; disarmed branches keep `throttle_rate`, `poison_rate`, `ack_on`, `deadlock_rate`, `disk_used`, the files one-roll, and `refresh_fail`. The auth cycle gate lives in catalog, checkout, and sync, and `next_auth_draw` starts at `0.0`. `pull_skip` is one loop and does not clear `ack_on`. `morning_fault_active` stays 0 while armed. Catalog and checkout skip `/entropy` in the user middleware. Bin histograms are dicts, not `prometheus_client`. Batch, catalog, checkout, and sync do not gain a failure coin of their own. Each process emits only its owned fields. Docker context becomes the repo root for these nine images only, with `.dockerignore` keeping `reports/` out. Default remains disarmed, so lesson 1–3 behavior does not change without a profile.

### PR 4 — Profile `morning-chaos`

- Title: `Add the morning-chaos scenario profile`
- Files: `src/sre_pca/scenario.py`, `src/sre_pca/fault.py` (`arm_entropy`, extra reset bases for catalog, checkout, sync), `tests/test_chaos_scenario.py`
- Depends on: PR 1 and PR 3 (live arm needs the endpoint; tests inject `arm_entropy` and do not open sockets)
- Description: `_run_chaos`, 60-minute `chaos` chapter, `regime_hold`, the exact event list, manifest `entropy.seed` flushed before pipeline on, optional `--seed`, no `fault … ON`. `collect` is keyword-only and defaults to a no-op. This PR does not start a thread and does not write the JSONL. `arm_entropy` catches `SystemExit` from `call_at`, posts `on=false` to all nine bases, and raises `RuntimeError`. Catalog, checkout, and sync join the reset list without becoming `describe_fault` kinds. The new `run_scenario` arguments are keyword-only so `test_morning._run` is unchanged. Fake-clock test asserts `baseline_end is None`, that rate kinds are not posted, and that a stubbed `SystemExit` on the third base disarms every base. `morning`, `morning-hops`, and `morning-open` do not arm. Interrupt resets. Analyze hints are only the two `sre-pca` lines. Do not print `sre-chaos-judge`. The harness warning when `scenario.start - load.start` exceeds 2 minutes is a print, not a hard fail, and it does not rewrite the mask.

### PR 5 — Collector and judge CLI

- Title: `Write the chaos sidecar and the judge command`
- Files: `src/sre_pca/scenario.py` (replace the no-op `collect` with the thread), `src/sre_pca/chaos_judge.py` (CLI), collector helper if it is not clearer inside `scenario.py`, `pyproject.toml` script `sre-chaos-judge`, `tests/test_chaos_cli.py`
- Depends on: PR 2 and PR 4
- Description: During the hour, poll `GET /entropy/bins?close=0` every 15 seconds and append a JSONL line only for a `t` not yet written. After the sleep, one `close=1` per service, write any new line including the partial, then reset. A missing owner is `gap`, not zeros. `tests/test_chaos_cli.py` splits `tests/fixtures/chaos_bin_v1.json` by the owner table, merges with `merge_owner_payloads`, and feeds the pure judge a one-row scores frame. Live refetch of raw series stays behind the CLI and is not what the test calls. Refuse a fit whose `summary.json` features are not `morning-user` or `morning`. Warn when `baseline_rule` is not `first_fraction`. Write `judgment.json` under the requested reports directory, including `smear`. Print local times via `local_iso` and the outcome counts. Add the third analyze hint. Do not embed a golden fraction.

### PR 6 — Lesson page

- Title: `Document the morning chaos bonus lesson`
- Files: `docs/modules/04-morning/lesson-4-sort-chaos.md`, `docs/modules/04-morning/README.md`, the profile list in `scripts/lab.ps1` and `scripts/lab.sh` help text, `scenario.py` top-of-file profile list if PR 4 left the docstring stale
- Depends on: PR 4 and PR 5 (commands must match the entry point)
- Description: Paste the lesson draft from this design. The page says armed attempts draw, not every user request, and that the training window includes a healthy prefix. Outcome words are the CLI strings, including `lost_impact`, `lost_quiet`, and `lost_gap`. Local time is "on this computer", not a hard-coded UTC−6. No measured fractions, no k, no variance, no `<details>` of a run that has not happened. README row: 60 minutes of scenario, 90 minutes of load, `scenario --profile morning-chaos`, practice is how the existing fits sort an hour that was never a timetable. Done-when matches this design. Do not edit lessons 1–3.
