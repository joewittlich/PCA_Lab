# Module 5, lesson 3: five traffic profiles

**Type:** Live lesson
**Previous:** [Lesson 2: Archetypes and diversity](lesson-2-archetypes-diversity.md)
**Next:** [Module 5 overview](README.md)
**Browser lesson:** [Five traffic profiles HTML](lesson-3-traffic-profiles.html)

## The learner question

How does a complex service respond when the new evidence comes from seasonality, a launch spike,
request-mix shift, capacity saturation, or a clustered error storm?

Each profile keeps the morning pipeline and entropy components. Each one changes the arrival shape,
work mix, or mechanism schedule. The learner should not infer that two runs are comparable only
because the report uses the same feature set.
Explicit chapter faults act alongside seeded entropy, rather than replacing it. The seed and the
fault schedule help explain the recorded outcomes; check the raw service evidence before attributing
an error to either source. In the spike and error-storm profiles, the load generator reads the
client-retry setting and retries a failed request up to twice. Compare request attempts with
caller-visible failures when revisiting those chapters.

## Run card

| Profile | Learner question | Load script | Scenario |
|---|---|---|---|
| Tide | Is the boundary sensitive to predictable demand cycles? | `load-morning-tide.js` | `--profile morning-tide` |
| Launch spike | Is the alarm volume, retry amplification, or a changed relationship? | `load-morning-spike.js` | `--profile morning-spike` |
| Mix shift | Does the boundary detect a changed routing/work shape at constant volume? | `load-morning-mix-shift.js` | `--profile morning-mix-shift` |
| Saturation | Does early pressure cross the boundary before caller failure becomes obvious? | `load-morning-saturation.js` | `--profile morning-saturation` |
| Error storm | Do different evidence methods separate symptom, geometry, and mechanism? | `load-morning-error-storm.js` | `--profile morning-error-storm` |

Every profile has:

- A 10-minute quiet baseline.
- 60 minutes of recorded work.
- A fixed pipeline and morning feature sets.
- A reproducible entropy seed.
- A run ID and named chapters.
- A `morning-user` and `morning` replay path.
- Frozen-versus-refit PCA and optional archetype views.

The pipeline is on during the baseline; seeded entropy starts afterward. In `files-storm`, the
files service draws independently for 60% errors and 50% throttling. An error takes precedence
if both draw, so without entropy about 20% of attempts are throttled. Compare the observed
responses with those settings: retries and seeded entropy can change caller-visible results.

## What you need

- Module 4 morning stack running.
- Module 1, Module 2, and Module 3 stacks down.
- `LOAD_SCRIPT` set only for the `load-bg` command.
- The matching scenario profile started after the load command returns.
- The same report directories used for any comparison.

## 1. Choose one profile

Do not compare profiles until you finish one run and write down its run ID, seed, chapter names,
local timestamp, one raw value, and units.

### Tide

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning-tide.js"
.\scripts\lab.ps1 load-bg 90m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-tide
```

```bash
LOAD_SCRIPT=/scripts/load-morning-tide.js ./scripts/lab.sh load-bg 90m 20
./scripts/lab.sh scenario --profile morning-tide
```

### Launch spike

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning-spike.js"
.\scripts\lab.ps1 load-bg 90m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-spike
```

```bash
LOAD_SCRIPT=/scripts/load-morning-spike.js ./scripts/lab.sh load-bg 90m 20
./scripts/lab.sh scenario --profile morning-spike
```

### Request-mix shift

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning-mix-shift.js"
.\scripts\lab.ps1 load-bg 90m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-mix-shift
```

```bash
LOAD_SCRIPT=/scripts/load-morning-mix-shift.js ./scripts/lab.sh load-bg 90m 20
./scripts/lab.sh scenario --profile morning-mix-shift
```

### Slow saturation

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning-saturation.js"
.\scripts\lab.ps1 load-bg 90m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-saturation
```

```bash
LOAD_SCRIPT=/scripts/load-morning-saturation.js ./scripts/lab.sh load-bg 90m 20
./scripts/lab.sh scenario --profile morning-saturation
```

### Clustered error storm

```powershell
$env:LOAD_SCRIPT = "/scripts/load-morning-error-storm.js"
.\scripts\lab.ps1 load-bg 90m 20
Remove-Item Env:LOAD_SCRIPT
.\scripts\lab.ps1 scenario --profile morning-error-storm
```

```bash
LOAD_SCRIPT=/scripts/load-morning-error-storm.js ./scripts/lab.sh load-bg 90m 20
./scripts/lab.sh scenario --profile morning-error-storm
```

## 2. First pass: observe and ask

Choose one local timestamp after the 10-minute baseline.

Record:

- The run ID and seed.
- The local clock and UTC row.
- One raw request, latency, queue, disk, or caller-status measurement.
- The units.
- The chapter name.
- Your first explanation or question.

Use [the Module 5 explorer notebook](../../../notebooks/module5_explorer.ipynb) after making the
first pass. It reads frozen/refit PCA, archetype, and diversity reports for the selected run.
When using a builder-generated compressed run, compare the chapter timestamps with the traffic
measurements from that same run. The builder scales the load profile and chapter timeline together;
the shorter run is not equivalent to a full-duration lesson.

## 3. Revisit the same run

Use one fit before the second pass:

```powershell
uv run sre-pca --run latest --features morning-user --train-chapters baseline --compare-refit --reports-dir reports/module5-profile-user
uv run sre-pca --run latest --features morning --train-chapters baseline --compare-refit --reports-dir reports/module5-profile-morning
uv run sre-chaos-diversity --run latest --reports-dir reports/module5-profile-diversity
```

```bash
uv run sre-pca --run latest --features morning-user --train-chapters baseline --compare-refit --reports-dir reports/module5-profile-user
uv run sre-pca --run latest --features morning --train-chapters baseline --compare-refit --reports-dir reports/module5-profile-morning
uv run sre-chaos-diversity --run latest --reports-dir reports/module5-profile-diversity
```

Optional archetype replay:

```text
uv run sre-archetypes --run latest --features morning --train-chapters baseline --compare-refit --n-archetypes 3 --reports-dir reports/module5-profile-archetypes
```

Return to the same timestamp and ask:

- Which geometry crossed first?
- Did refitting absorb the entire chapter or preserve a boundary breach?
- Did request volume explain the result, or did a routing or mechanism mix matter?
- Did the sidecar show caller impact or a plausible mechanism?
- What remains uncertain?

## When you are done

You are complete when you can:

- Name one profile and its traffic shape.
- Cite one UTC/local timestamp and one raw measurement.
- Explain the frozen-versus-refit fact for that row.
- Distinguish PCA reconstruction, archetype boundary, and sidecar diversity.
- Name one next check that geometry alone cannot complete.
