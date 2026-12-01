# Troubleshooting

Start with the symptom, then run the smallest safe check. Preserve the run manifest and reports before deleting Docker volumes.

## Docker is not running

Symptom:

- `docker info` fails
- The lab says Docker is not running

Check:

```bash
docker info
```

On Windows or macOS, start Docker Desktop and wait for Engine running. On Linux, start Docker and verify group membership:

```bash
sudo systemctl start docker
newgrp docker
```

Return to [live prerequisites](../start/live-prerequisites.md).

## A port is already in use

Symptom:

- Docker reports that port 3000, 9090, 8000, or another host port is allocated

Copy `.env.example` to `.env`, change the host port, and restart the stack.

Example:

```dotenv
PROMETHEUS_PORT=9091
GRAFANA_PORT=3001
APP_PORT=8010
```

Set matching host variables for later commands:

```bash
export PROM_URL=http://localhost:9091
export APP_URL=http://localhost:8010
```

```powershell
$env:PROM_URL = "http://localhost:9091"
$env:APP_URL = "http://localhost:8010"
```

## Prometheus targets are down

Symptom:

- `status` shows a target as `down`

Wait about 30 seconds after startup, then repeat:

```bash
./scripts/lab.sh status
./scripts/lab.sh logs <service>
```

```powershell
.\scripts\lab.ps1 status
.\scripts\lab.ps1 logs <service>
```

For the demo app:

```bash
docker compose logs demo-app
```

## Prometheus has too little data

Symptom:

- Analysis reports that Prometheus returned too little data
- The analysis falls back to synthetic data

Check that:

- The matching stack is running
- Load is running
- A few minutes have elapsed
- Prometheus targets are `up`

Use `--source prometheus` to make fallback-to-synthetic behavior fail explicitly:

```bash
./scripts/lab.sh analyze --source prometheus --run latest
```

## The run or time window is wrong

Symptom:

- The analysis misses the scenario
- The score window starts at the wrong time

Use `--run latest` or the exact UTC run ID:

```bash
./scripts/lab.sh analyze --source prometheus --run <run_id>
```

Do not use `--minutes` for a recorded scenario unless you intentionally want a lookback from the current moment.

Review [Report anatomy](../reports/report-anatomy.md) and [the run manifest](../../reports/runs/) when manifests are available.

## Baseline rule is `first_fraction`

Symptom:

- `summary.json` shows `baseline_rule: "first_fraction"`

A manifest baseline had fewer than 20 usable samples after the two-minute margin.

For short custom scenarios:

- Run load long enough to leave at least 20 baseline samples
- Use `--baseline-minutes N` only if that window is known-normal
- Inspect `baseline_start` and `baseline_end`

Do not assume the first 40% is healthy. Confirm it in Grafana or another evidence source.

## `source=synthetic` appears

Symptom:

- `summary.json` reports `source: "synthetic"`

Prometheus was unavailable or returned too little data and the analysis used generated metrics.

Use `--source prometheus` to surface the live-data failure:

```bash
./scripts/lab.sh analyze --source prometheus --run latest
```

For an intentional offline run:

```bash
./scripts/lab.sh synthetic
```

## The wrong stack or feature set is active

Symptom:

- Dependency or morning metrics are missing
- The idle demo-app dashboard is being scored

Check the lesson's stack:

- Module 1: `up`
- Module 2: `up-dependencies`
- Module 4: `up-morning`

Check the feature set:

| Lesson | Use |
|---|---|
| Module 1 or Module 3 | `--features app` |
| Module 2 | `--features dependencies` |
| Morning user-facing result | `--features morning-user` |
| Morning pipeline result | `--features morning` |

The [command reference](commands.md) lists profiles and feature sets.

## A report or plot is missing

Check the `--reports-dir` value:

```bash
ls reports
```

```powershell
Get-ChildItem reports
```

Each analysis run should be written to a separate directory if comparing feature sets or model settings.

## PowerShell blocks the script

Symptom:

- PowerShell says script execution is disabled

Set RemoteSigned for the current user:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Or bypass policy once:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\lab.ps1 up
```

## Shell script permission is denied

```bash
chmod +x scripts/bootstrap.sh scripts/lab.sh
```

Or run the shell script through Bash:

```bash
bash scripts/lab.sh up
```

## uv is not found

Open a new terminal after uv installation. On Windows, uv is commonly in `%USERPROFILE%\ .local\bin`; remove the extra space in a real path.

Alternative virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## The Docker images cannot be downloaded

Check Docker Desktop proxy settings and system proxy or corporate firewall settings.

For uv:

```bash
export HTTPS_PROXY=...
```

```powershell
$env:HTTPS_PROXY = "..."
```

Do not store proxy credentials in repository `.env` or documentation.

## Start from a clean state

This deletes Prometheus and Grafana volumes:

```bash
./scripts/lab.sh nuke
./scripts/lab.sh up
```

```powershell
.\scripts\lab.ps1 nuke
.\scripts\lab.ps1 up
```

Copy important reports and run manifests before nuking a workspace.
