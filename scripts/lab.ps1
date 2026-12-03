<#
.SYNOPSIS
  Day-to-day commands for the SRE PCA lab on Windows (PowerShell 5.1+ or 7+).
.EXAMPLE
  .\scripts\lab.ps1 up
  .\scripts\lab.ps1 load 30m 40
  .\scripts\lab.ps1 fault latency 300
  .\scripts\lab.ps1 analyze --run latest
#>
param(
    [Parameter(Position = 0)][string]$Command = "help",
    [Parameter(Position = 1, ValueFromRemainingArguments = $true)][string[]]$Rest = @()
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$AppPort  = if ($env:APP_PORT) { $env:APP_PORT } else { "8000" }
$PromPort = if ($env:PROMETHEUS_PORT) { $env:PROMETHEUS_PORT } else { "9090" }
$GrafPort = if ($env:GRAFANA_PORT) { $env:GRAFANA_PORT } else { "3000" }
if (-not $env:APP_URL)  { $env:APP_URL  = "http://localhost:$AppPort" }
if (-not $env:PROM_URL) { $env:PROM_URL = "http://localhost:$PromPort" }

function Invoke-Compose {
    docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose $args failed (exit $LASTEXITCODE)" }
}

function Test-Container([string]$Name) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "SilentlyContinue"
    docker inspect $Name *> $null
    $present = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = $prev
    return $present
}

function Get-ComposeFileArgs {
    # load/load-stop must use the same files as the running stack. The base file
    # alone recreates demo-app without DB_URL and treats db and external as orphans.
    # The morning file is the same kind of override: without it, k6 loses CATALOG_URL.
    if (Test-Container "catalog") {
        return @("-f", "docker-compose.yml", "-f", "docker-compose.morning.yml")
    }
    if (Test-Container "db") {
        return @("-f", "docker-compose.yml", "-f", "docker-compose.dependencies.yml")
    }
    return @()
}

function Invoke-Py {
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        uv run @args
    } elseif (Test-Path ".venv\Scripts\python.exe") {
        $env:PATH = "$PWD\.venv\Scripts;$env:PATH"
        $exe = $args[0]; $rest = @($args | Select-Object -Skip 1)
        & $exe @rest
    } else {
        throw "Neither uv nor .venv found. Run .\scripts\bootstrap.ps1 (or see README pip fallback)."
    }
}

function Test-DockerEngine {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "SilentlyContinue"
    try { docker info *> $null; $ok = ($LASTEXITCODE -eq 0) } catch { $ok = $false }
    finally { $ErrorActionPreference = $prev }
    return $ok
}

function Assert-Docker {
    if (-not (Test-DockerEngine)) {
        throw "Docker is not running. Start Docker Desktop (Start menu) and wait until it says 'Engine running', then retry."
    }
}

function Show-Usage {
@"
Usage: .\scripts\lab.ps1 <command> [args]

Stack:    up | up-dependencies | up-morning | down | down-dependencies | down-morning | nuke | status | logs [service]
          up-dependencies is module 2 (docs/modules/02-dependencies/). Bring the module 1 stack down first.
          up-morning is module 4 (docs/modules/04-morning/). Bring the module 1 or module 2 stack down first.
Load:     load [dur] [rps] | load-bg [dur] [rps] | load-stop
Faults:   fault latency <ms> | fault cpu on|off | fault errors <rate> | fault retries <n> | fault reset | fault status
          fault client_retries <n> | fault downstream <ms> | fault timeout <ms> | fault leak <mb> | fault leak_release
          fault db_scan <rows> | fault db_lock on|off | fault db_errors <rate> | fault external_latency <ms> | fault external_errors <rate> | fault breaker on|off
          fault pipeline on|off | fault worker_ack on|off | fault poison <rate> | fault queue_throttle <rate> | fault deadlock <rate> | fault disk <fraction> | fault files_errors <rate> | fault files_throttle <rate> | fault auth_refresh on|off
          scenario [--baseline-min 5 --fault-min 2 --gap-min 2 | --profile long | --profile dependencies | --profile dependencies-long | --profile day | --profile day-batch | --profile morning | --profile morning-hops | --profile morning-open | --profile morning-chaos]
          | --profile morning-tide | --profile morning-spike | --profile morning-mix-shift | --profile morning-saturation | --profile morning-error-storm
          --profile long is module 1 lesson 2 (docs/modules/01-one-service/)
          --profile dependencies is module 2 lesson 1. --profile dependencies-long is module 2 lesson 2 (docs/modules/02-dependencies/)
          --profile day is module 3 lesson 1. --profile day-batch is module 3 lesson 2 (docs/modules/03-regimes/). Set LOAD_SCRIPT=/scripts/load-day.js for those two loads.
          --profile morning, morning-hops, morning-open, and morning-chaos are module 4 (docs/modules/04-morning/). Set LOAD_SCRIPT=/scripts/load-morning.js.
          --profile morning-tide, morning-spike, morning-mix-shift, morning-saturation, and morning-error-storm are Module 5 traffic experiments. Set the matching load-morning-*.js script. The default feature set is the wrong one for these runs.
Analysis: analyze [--run latest | --minutes 40 ...] | synthetic | notebook | exporter | test | test-short | test-dependencies
          test-dependencies checks lesson 1 wiring and the lesson 2 breaker. The stack must be up, and a lesson must not be running.
"@
}

switch ($Command) {
    "up"     { Assert-Docker; Invoke-Compose up -d --build; & $PSCommandPath status }
    "up-dependencies" {
        Assert-Docker
        Invoke-Compose -f docker-compose.yml -f docker-compose.dependencies.yml up -d --build
        & $PSCommandPath status
    }
    "up-morning" {
        Assert-Docker
        Invoke-Compose -f docker-compose.yml -f docker-compose.morning.yml up -d --build
        & $PSCommandPath status
    }
    "down"   { Invoke-Compose down }
    "down-dependencies" { Invoke-Compose -f docker-compose.yml -f docker-compose.dependencies.yml --profile load down }
    "down-morning" { Invoke-Compose -f docker-compose.yml -f docker-compose.morning.yml --profile load down }
    "nuke"   { Invoke-Compose --profile load down -v }
    "status" {
        Invoke-Compose ps
        Write-Host ""
        try {
            $t = Invoke-RestMethod "$($env:PROM_URL)/api/v1/targets" -TimeoutSec 3
            Write-Host "Prometheus targets:"
            foreach ($x in $t.data.activeTargets) { "  {0,-18} {1,-7} {2}" -f $x.labels.job, $x.health, $x.lastError }
        } catch { Write-Host "  (Prometheus not reachable at $($env:PROM_URL) yet)" }
        Write-Host ""
        Write-Host "Grafana:    http://localhost:$GrafPort  (admin / admin)"
        Write-Host "Prometheus: $($env:PROM_URL)"
        Write-Host "Demo app:   $($env:APP_URL)/docs"
    }
    "logs"   { docker compose logs -f @Rest }
    "load" {
        Assert-Docker
        $env:LOAD_DURATION = if ($Rest.Count -ge 1) { $Rest[0] } else { "10m" }
        $env:LOAD_RPS      = if ($Rest.Count -ge 2) { $Rest[1] } else { "20" }
        try { Invoke-Py python -m sre_pca.runs load-start --duration $env:LOAD_DURATION --rps $env:LOAD_RPS }
        catch { Write-Host "warning: could not write the run manifest" }
        $files = @(Get-ComposeFileArgs)
        try {
            # --no-deps keeps a running module 2 app. Reconciling it from the base file drops DB_URL.
            if ($files.Count -gt 0) { Invoke-Compose @files --profile load run --no-deps --rm k6 }
            else { Invoke-Compose --profile load run --rm k6 }
        } catch {
            if ($LASTEXITCODE -in 105, 130) { Write-Host "load stopped" }
            else { throw }
        } finally {
            try { Invoke-Py python -m sre_pca.runs load-end } catch { Write-Host "warning: could not record the load end time" }
        }
    }
    "load-bg" {
        Assert-Docker
        $env:LOAD_DURATION = if ($Rest.Count -ge 1) { $Rest[0] } else { "10m" }
        $env:LOAD_RPS      = if ($Rest.Count -ge 2) { $Rest[1] } else { "20" }
        try { Invoke-Py python -m sre_pca.runs load-start --duration $env:LOAD_DURATION --rps $env:LOAD_RPS }
        catch { Write-Host "warning: could not write the run manifest" }
        Invoke-Compose @(Get-ComposeFileArgs) --profile load up -d k6
        Write-Host "k6 running in background: .\scripts\lab.ps1 logs k6"
    }
    "load-stop" {
        $files = Get-ComposeFileArgs
        Invoke-Compose @files --profile load stop k6
        Invoke-Compose @files --profile load rm -f k6
        try { Invoke-Py python -m sre_pca.runs load-end } catch { Write-Host "warning: could not record the load end time" }
    }
    "fault"     { Invoke-Py sre-fault @Rest }
    "scenario"  { Invoke-Py sre-scenario @Rest }
    "analyze"   { Invoke-Py sre-pca @Rest }
    "synthetic" { Invoke-Py sre-pca --source synthetic @Rest }
    "notebook"  { Invoke-Py jupyter lab --notebook-dir=notebooks }
    "exporter"  { Invoke-Py sre-pca-exporter @Rest }
    "test"       { Invoke-Py pytest -q }
    "test-short" { Invoke-Py pytest -q -m short_run }
    "test-dependencies" { Invoke-Py pytest -q -m dependencies_smoke }
    default     { Show-Usage }
}
