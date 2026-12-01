# Live prerequisites

Use this page before starting Docker for a live exercise.

The first live image build may take several minutes and download about 1.5 GB of Docker images. Plan for about 4 GB of Docker memory and 3 GB of free disk space.

## Required tools

| Tool | Purpose |
|---|---|
| Git | Get and update the repository |
| Docker Engine or Docker Desktop | Run the demo service and observability stack |
| Docker Compose v2 | Start the stacks |
| uv, or a project `.venv` | Run Python analysis and tests |

The bootstrap scripts install missing tools and are safe to rerun. They use platform package managers and may require a reboot or sign-out.

## Windows

Open an administrator PowerShell for bootstrap only:

```powershell
cd C:\dev\PCA_Lab
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap.ps1
```

After the prerequisites are installed:

1. Start Docker Desktop.
2. Wait until Docker reports that the engine is running.
3. Open a normal PowerShell.
4. Run commands with `.\scripts\lab.ps1`.

If script execution is blocked, a current-user setting is sufficient:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Docker Desktop on Windows runs containers in a WSL 2 VM. A Linux distribution is not required for the lab.

## macOS

```bash
cd ~/dev/PCA_Lab
./scripts/bootstrap.sh
open -a Docker
```

Wait until Docker Engine is running. Docker Desktop is the default, but an engine that provides `docker compose` may also work.

After cloning, make shell scripts executable:

```bash
chmod +x scripts/bootstrap.sh scripts/lab.sh
```

## Linux

```bash
cd ~/dev/PCA_Lab
./scripts/bootstrap.sh
```

On Linux, add the Docker group and start Docker if required:

```bash
newgrp docker
sudo systemctl start docker
```

You may need to log out and back in after Docker group membership changes.

## Without uv

A virtual environment is an alternative:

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

The lab scripts prefer uv and fall back to `.venv` when uv is not available.

## Host ports

Defaults:

| Service | Default |
|---|---:|
| Grafana | 3000 |
| Prometheus | 9090 |
| Demo app | 8000 |
| node-exporter | 9100 |
| OTel HTTP | 4318 |
| OTel gRPC | 4317 |
| OTel Prometheus export | 8889 |

Copy `.env.example` to `.env` to change a host port.

If you change the Prometheus port, pass the matching URL to later commands:

```bash
export PROM_URL=http://localhost:9091
```

```powershell
$env:PROM_URL = "http://localhost:9091"
```

If you change the demo app port, set `APP_URL` before fault or scenario commands.

## Verify Docker

```bash
docker info
docker compose version
```

```powershell
docker info
docker compose version
```

Do not continue if Docker cannot answer both commands.

## Ready checklist

Before generating traffic:

- Docker Engine is running.
- Git and uv or `.venv` are available.
- Port 3000, 9090, 8000, and 9100 are free or changed in `.env`.
- You have two terminals for a live lesson.
- You know which stack the lesson uses.

Continue with [the live quick start](quickstart.md).

After setup, use [the technology stack guide](../technology-stack/README.md) to understand the containers, services, telemetry, Python package, and reports.
