"""Consistency checks for learner-facing documentation."""

import csv
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote

import pytest
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("exercise", ["saved-comparison", "incident"])
def test_saved_comparison_matches_evidence_and_catalog(exercise):
    module = ROOT / "docs" / "modules" / "05-boundaries"
    page = BeautifulSoup((module / f"en-US/{exercise}.html").read_text(encoding="utf-8"), "html.parser")
    with (module / f"evidence/{exercise}.csv").open(encoding="utf-8", newline="") as source:
        samples = list(csv.DictReader(source))
    observed = page.select("#first-pass tbody tr")
    assert len(observed) == len(samples) == 2
    local_clock = timezone(timedelta(hours=-6))
    for row, sample in zip(observed, samples, strict=True):
        instant = datetime.fromisoformat(sample["timestamp_utc"])
        assert datetime.fromisoformat(row.time["datetime"].replace("Z", "+00:00")) == instant
        assert row.time.get_text() == instant.astimezone(local_clock).strftime("%H:%M:%S")
        latency = "user_lat_p95" if exercise == "incident" else "lat_p95"
        assert row.td.get_text() == f"{float(sample[latency]) * 1000:.1f}"
        if exercise == "incident":
            assert row.select("td")[1].get_text() == f"{float(sample['user_5xx_ratio']) * 100:.1f}%"
            assert sample["run_id"] in page.get_text()

    sample = samples[1]
    prefix = "incident" if exercise == "incident" else "boundary"
    results = page.select("#second-pass details tbody tr")
    labels = [header.get_text() for header in page.select("#second-pass thead th")[1:]]
    for row, model in zip(results, ("frozen", "refit"), strict=True):
        assert [cell["data-label"] for cell in row.select("td")] == labels
        assert row.th["data-key"] == f"{prefix}.{model}"
        assert [cell.get_text() for cell in row.select("td")] == [
            f"{float(sample[f'{model}_recon_error']):.3f}",
            f"{float(sample[f'{model}_threshold']):.3f}",
            sample[f"{model}_status"],
        ]
    catalog = json.loads((module / f"en-US/{exercise}.strings.json").read_text(encoding="utf-8"))
    keyed = page.select("[data-key]")
    assert len(keyed) == len(catalog["strings"])
    assert catalog == {"locale": "en-US", "strings": {item["data-key"]: item.get_text() for item in keyed}}


def _markdown_files() -> list[Path]:
    excluded = {".git", ".venv", "jWitt_scribbles"}
    files = [ROOT / "README.md"]
    for path in (ROOT / "docs").rglob("*.md"):
        files.append(path)
    for path in (ROOT / "src").rglob("*.md"):
        if not any(part in excluded for part in path.parts):
            files.append(path)
    return sorted(set(files))


def test_relative_markdown_links_resolve():
    pattern = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
    missing = []
    for source in _markdown_files():
        if not source.is_file():
            continue
        text = source.read_text(encoding="utf-8")
        for match in pattern.findall(text):
            target = match.strip()
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = target.split(maxsplit=1)[0].strip("\"'")
            target = unquote(target.split("#", 1)[0])
            if not target:
                continue
            resolved = (source.parent / target).resolve()
            if not resolved.exists():
                missing.append(f"{source.relative_to(ROOT)} -> {target}")

    assert not missing, "Broken relative Markdown links:\n" + "\n".join(missing)


def test_relative_markdown_heading_links_resolve():
    pattern = re.compile(r"\[[^\]]*\]\(([^)]+)\)")

    def slug(text: str) -> str:
        text = re.sub(r"<[^>]*>", "", text).strip().lower()
        text = re.sub(r"[^\w\- ]", "", text)
        return re.sub(r"\s+", "-", text)

    missing = []
    for source in _markdown_files():
        if not source.is_file():
            continue
        text = source.read_text(encoding="utf-8")
        for match in pattern.findall(text):
            target = match.strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            if "#" not in target:
                continue
            file_part, anchor = target.split("#", 1)
            file_part = unquote(file_part)
            if not file_part:
                target_file = source
            else:
                target_file = (source.parent / file_part).resolve()
            if not target_file.is_file():
                continue
            if target_file.suffix.lower() not in {".md", ".markdown"}:
                continue
            heading_text = target_file.read_text(encoding="utf-8")
            headings = {
                slug(match.group(1))
                for match in re.finditer(r"^#{1,6}\s+(.+?)\s*$", heading_text, re.MULTILINE)
            }
            anchor = unquote(anchor.lower())
            if anchor not in headings:
                missing.append(
                    f"{source.relative_to(ROOT)} -> "
                    f"{target_file.relative_to(ROOT)}#{anchor}"
                )

    assert not missing, "Broken relative Markdown heading links:\n" + "\n".join(missing)


def test_module1_pages_share_the_learning_template():
    overview = (ROOT / "docs" / "modules" / "01-one-service" / "README.md").read_text(encoding="utf-8")
    single = (ROOT / "docs" / "modules" / "01-one-service" / "lesson-1-single-faults.md").read_text(encoding="utf-8")
    combined = (ROOT / "docs" / "modules" / "01-one-service" / "lesson-2-combined.md").read_text(encoding="utf-8")

    assert "## Run card" in overview
    assert "## Follow one result" in overview
    assert "## When you are done" in overview
    assert "## Documents for this module" in overview
    assert "**Type:** Module overview" in overview
    assert "**Live prerequisite:**" in overview
    assert "**Recorded alternative:**" in overview

    for lesson in (single, combined):
        assert "## The learner question" in lesson
        assert "## Run card" in lesson
        assert "**Type:** Live lesson" in lesson
        assert "**Previous:**" in lesson
        assert "**Next:**" in lesson
        assert "## What you need" in lesson
        assert "## What you will observe" in lesson
        assert "## Where help is" in lesson
        assert "## 4. First pass" in lesson or "### First pass: observe and ask" in lesson
        assert re.search(r"^#{2,4} .*Second pass:", lesson, re.MULTILINE)
        assert "## When you are done" in lesson


def test_module1_learner_walkthrough_is_complete():
    walkthrough = (ROOT / "docs" / "start" / "learner-walkthrough.md").read_text(encoding="utf-8")

    assert "## 1. First pass: observe" in walkthrough
    assert "## 3. Choose help only for the question" in walkthrough
    assert "## 4. Second pass: revisit" in walkthrough
    assert "## 5. Verify the explanation" in walkthrough
    assert "run ID" in walkthrough
    assert "local timestamp" in walkthrough
    assert "raw measurement" in walkthrough
    assert "User impact check" in walkthrough


def test_all_module_overviews_and_lessons_share_the_core_template():
    module_dirs = (
        ROOT / "docs" / "modules" / "02-dependencies",
        ROOT / "docs" / "modules" / "03-regimes",
        ROOT / "docs" / "modules" / "04-morning",
    )
    for module_dir in module_dirs:
        overview = (module_dir / "README.md").read_text(encoding="utf-8")
        assert "## The learner question" in overview
        assert "## Run card" in overview
        assert "## Documents for this module" in overview
        assert "**Type:** Module overview" in overview
        assert "**Live prerequisite:**" in overview

        for lesson in sorted(module_dir.glob("lesson-*.md")):
            text = lesson.read_text(encoding="utf-8")
            assert "## The learner question" in text, str(lesson.relative_to(ROOT))
            assert "## Run card" in text, str(lesson.relative_to(ROOT))
            assert "**Type:** Live lesson" in text or "**Type:** Live bonus" in text, str(lesson.relative_to(ROOT))
            assert "**Previous:**" in text, str(lesson.relative_to(ROOT))
            assert "**Next:**" in text, str(lesson.relative_to(ROOT))
            assert "## What you need" in text, str(lesson.relative_to(ROOT))
            assert "## What you will observe" in text, str(lesson.relative_to(ROOT))
            assert "## Where help is" in text, str(lesson.relative_to(ROOT))
            assert "## When you are done" in text, str(lesson.relative_to(ROOT))


def test_module0_recorded_exercise_is_presented_as_a_module():
    module_dir = ROOT / "docs" / "modules" / "00-first-on-call"
    overview = (module_dir / "README.md").read_text(encoding="utf-8")
    assert "**Type:** Module overview" in overview
    assert "**Next module:**" in overview
    assert "## Documents for this module" in overview
    assert "## When you are done" in overview

    expected = (
        "en-US/index.html",
        "en-US/README.md",
        "en-US/prediction-exercises.md",
        "en-US/translation-guide.html",
        "evidence/scores.csv",
        "evidence/summary.json",
        "localize.py",
    )
    for name in expected:
        assert (module_dir / name).is_file(), name


def test_report_artifacts_match_the_analysis_cli():
    cli = (ROOT / "src" / "sre_pca" / "cli.py").read_text(encoding="utf-8")
    report_page = (ROOT / "docs" / "reports" / "report-anatomy.md").read_text(encoding="utf-8")
    artifacts = (
        "pca_scree_scatter.png",
        "recon_error.png",
        "raw_metrics.png",
        "scores.csv",
        "summary.json",
    )

    for artifact in artifacts:
        assert artifact in cli, artifact
        assert artifact in report_page, artifact


def test_summary_fields_match_the_analysis_cli_and_report_page():
    cli = (ROOT / "src" / "sre_pca" / "cli.py").read_text(encoding="utf-8")
    report_page = (ROOT / "docs" / "reports" / "report-anatomy.md").read_text(encoding="utf-8")
    fields = (
        "source",
        "run_id",
        "query_start",
        "query_end",
        "baseline_rule",
        "train_chapters",
        "fault_intervals",
        "features",
    )

    for field in fields:
        assert f'"{field}"' in cli, field
        assert f"`{field}`" in report_page, field


def test_run_manifest_fields_match_the_runs_module_and_report_page():
    runs = (ROOT / "src" / "sre_pca" / "runs.py").read_text(encoding="utf-8")
    scenario = (ROOT / "src" / "sre_pca" / "scenario.py").read_text(encoding="utf-8")
    report_page = (ROOT / "docs" / "reports" / "report-anatomy.md").read_text(encoding="utf-8")
    sources = {
        "run_id": runs,
        "load": runs,
        "scenario": runs,
        "events": runs,
        "chapters": scenario,
    }

    for field, source in sources.items():
        assert f'"{field}"' in source or f"{field}" in source, field
        assert field in report_page, field


def test_technology_stack_has_landing_and_focused_pages():
    technology_dir = ROOT / "docs" / "technology-stack"
    required = (
        "README.md",
        "data-path.md",
        "docker-compose.md",
        "demo-services-and-load.md",
        "telemetry-and-observability.md",
        "python-and-analysis.md",
        "run-and-report-lifecycle.md",
    )

    for name in required:
        assert (technology_dir / name).is_file(), name

    landing = (technology_dir / "README.md").read_text(encoding="utf-8")
    for name in required[1:]:
        assert name in landing, name


def test_technology_stack_matches_setup_and_infrastructure_files():
    technology_dir = ROOT / "docs" / "technology-stack"
    docker_page = (technology_dir / "docker-compose.md").read_text(encoding="utf-8")
    telemetry_page = (technology_dir / "telemetry-and-observability.md").read_text(encoding="utf-8")
    python_page = (technology_dir / "python-and-analysis.md").read_text(encoding="utf-8")
    lifecycle_page = (technology_dir / "run-and-report-lifecycle.md").read_text(encoding="utf-8")

    compose_files = (
        "docker-compose.yml",
        "docker-compose.dependencies.yml",
        "docker-compose.morning.yml",
    )
    for name in compose_files:
        assert (ROOT / name).is_file(), name
        assert name in docker_page, name

    bootstrap_files = (
        "scripts/bootstrap.ps1",
        "scripts/bootstrap.sh",
    )
    prerequisites = (ROOT / "docs" / "start" / "live-prerequisites.md").read_text(encoding="utf-8")
    for name in bootstrap_files:
        assert (ROOT / name).is_file(), name
        assert name.rsplit("/", 1)[-1] in prerequisites, name

    assert "OpenTelemetry" in telemetry_page
    assert "Prometheus" in telemetry_page
    assert "Grafana" in telemetry_page
    assert "uv" in python_page
    assert ".venv" in python_page
    assert "UTC" in lifecycle_page
    assert "Local" in lifecycle_page


def test_html_module_sites_have_indexes_and_lesson_pages():
    modules = {
        "01-one-service": (
            "lesson-1-single-faults.html",
            "lesson-2-combined-faults.html",
        ),
        "02-dependencies": (
            "lesson-1-where-it-sits.html",
            "lesson-2-wave-and-breaker.html",
        ),
        "03-regimes": (
            "lesson-1-busy-day.html",
            "lesson-2-the-job.html",
        ),
        "04-morning": (
            "lesson-1-the-job.html",
            "lesson-2-three-hops.html",
            "lesson-3-overlapping-morning.html",
            "lesson-4-sort-chaos.html",
        ),
    }

    for module_name, lesson_names in modules.items():
        module_dir = ROOT / "docs" / "modules" / module_name
        assert (module_dir / "index.html").is_file(), module_name
        for lesson_name in lesson_names:
            lesson = module_dir / lesson_name
            assert lesson.is_file(), str(lesson.relative_to(ROOT))
            text = lesson.read_text(encoding="utf-8")
            assert "<nav" in text, lesson_name
            assert "First pass" in text, lesson_name
            assert "Second pass" in text, lesson_name
            assert "When you are done" in text, lesson_name


def test_html_live_lessons_match_the_browser_parity_gate():
    modules = {
        "01-one-service": ("lesson-1-single-faults.html", "lesson-2-combined-faults.html"),
        "02-dependencies": ("lesson-1-where-it-sits.html", "lesson-2-wave-and-breaker.html"),
        "03-regimes": ("lesson-1-busy-day.html", "lesson-2-the-job.html"),
        "04-morning": (
            "lesson-1-the-job.html",
            "lesson-2-three-hops.html",
            "lesson-3-overlapping-morning.html",
            "lesson-4-sort-chaos.html",
        ),
    }

    for module_name, lesson_names in modules.items():
        for lesson_name in lesson_names:
            lesson = ROOT / "docs" / "modules" / module_name / lesson_name
            text = lesson.read_text(encoding="utf-8")
            assert "The learner question" in text, lesson_name
            assert "Run card" in text, lesson_name
            assert "Start" in text, lesson_name
            assert "First pass" in text, lesson_name
            assert "Choose help" in text, lesson_name
            assert "Second pass" in text, lesson_name
            assert "When you are done" in text, lesson_name
            assert "Stop and preserve" in text, lesson_name
            assert text.count("Scenario timeline") <= 1, lesson_name
            assert text.count("Stop and preserve") <= 1, lesson_name


def test_live_html_browser_structure():
    module_dirs = (
        ROOT / "docs" / "modules" / "01-one-service",
        ROOT / "docs" / "modules" / "02-dependencies",
        ROOT / "docs" / "modules" / "03-regimes",
        ROOT / "docs" / "modules" / "04-morning",
    )

    for module_dir in module_dirs:
        for html in module_dir.glob("*.html"):
            text = html.read_text(encoding="utf-8")
            assert '<meta name="viewport"' in text, html.relative_to(ROOT)
            assert '<a class="skip"' in text, html.relative_to(ROOT)
            assert '<link rel="stylesheet" href="../lesson.css">' in text, html.relative_to(ROOT)
            assert "<nav" in text, html.relative_to(ROOT)
            assert "<h1>" in text, html.relative_to(ROOT)
            assert text.count("Stop and preserve") <= 1, html.relative_to(ROOT)
            assert text.count("Scenario timeline") <= 1, html.relative_to(ROOT)


def test_html_lesson_local_links_resolve():
    missing = []
    for html in (ROOT / "docs").rglob("*.html"):
        text = html.read_text(encoding="utf-8")
        for target in re.findall(r'(?:href|src)="([^"]+)"', text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = unquote(target.split("#", 1)[0])
            if not target:
                continue
            resolved = (html.parent / target).resolve()
            if not resolved.exists():
                missing.append(f"{html.relative_to(ROOT)} -> {target}")

    assert not missing, "Broken local HTML links:\n" + "\n".join(missing)


def test_html_markdown_ownership_is_documented():
    ownership = (
        ROOT / "docs" / "contributing" / "html-markdown-ownership.md"
    ).read_text(encoding="utf-8")
    docs_index = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    template = (
        ROOT / "docs" / "contributing" / "lesson-template.md"
    ).read_text(encoding="utf-8")

    assert "Source of truth by content" in ownership
    assert "HTML" in ownership
    assert "Markdown" in ownership
    assert "html-markdown-ownership.md" in docs_index
    assert "HTML and Markdown ownership" in template


def test_recorded_evidence_is_synchronized_across_html_and_markdown():
    import csv
    import json

    module_dir = ROOT / "docs" / "modules" / "00-first-on-call"
    scores = module_dir / "evidence" / "scores.csv"
    summary = module_dir / "evidence" / "summary.json"
    index = (module_dir / "en-US" / "index.html").read_text(encoding="utf-8")
    guide = (module_dir / "en-US" / "README.md").read_text(encoding="utf-8")

    with scores.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    data = json.loads(summary.read_text(encoding="utf-8"))

    assert len(rows) == data["rows"] == 32
    assert "1.102" in index
    assert "117,321.909" in index
    assert "279,907.366" in index
    assert "22 training rows" in guide
    assert "two held-out normal rows" in guide
    assert "seven rows during one injected delay" in guide


def test_feature_set_and_report_schema_html_match_implementation():
    prom = (ROOT / "src" / "sre_pca" / "prom.py").read_text(encoding="utf-8")
    cli = (ROOT / "src" / "sre_pca" / "cli.py").read_text(encoding="utf-8")
    runs = (ROOT / "src" / "sre_pca" / "runs.py").read_text(encoding="utf-8")
    scenario = (ROOT / "src" / "sre_pca" / "scenario.py").read_text(encoding="utf-8")
    feature_page = (ROOT / "docs" / "reference" / "feature-sets.html").read_text(encoding="utf-8")
    schema_page = (ROOT / "docs" / "reference" / "report-schema.html").read_text(encoding="utf-8")

    for feature_set in ("app", "dependencies", "morning-user", "morning"):
        assert f'"{feature_set}"' in prom, feature_set
        assert feature_set in feature_page, feature_set

    for field in (
        "source",
        "run_id",
        "query_start",
        "query_end",
        "baseline_rule",
        "train_chapters",
        "fault_intervals",
        "features",
    ):
        assert f'"{field}"' in cli, field
        assert field in schema_page, field

    sources = {
        "run_id": runs,
        "load": runs,
        "scenario": runs,
        "events": runs,
        "chapters": scenario,
    }
    for manifest_field, source in sources.items():
        assert manifest_field in source, manifest_field
        assert manifest_field in schema_page, manifest_field


def test_shared_html_reference_pages_exist():
    required = (
        "docs/index.html",
        "docs/start/setup.html",
        "docs/reports/report-anatomy.html",
        "docs/concepts/glossary.html",
        "docs/reference/commands.html",
        "docs/reference/troubleshooting.html",
        "docs/modules/01-one-service/pca.html",
    )
    for name in required:
        assert (ROOT / name).is_file(), name


def test_module1_html_lessons_have_full_lesson_flow():
    lesson_dir = ROOT / "docs" / "modules" / "01-one-service"
    single = (lesson_dir / "lesson-1-single-faults.html").read_text(encoding="utf-8")
    combined = (lesson_dir / "lesson-2-combined-faults.html").read_text(encoding="utf-8")

    for lesson in (single, combined):
        assert "The learner question" in lesson
        assert "Run card" in lesson
        assert "First pass" in lesson
        assert "Choose help" in lesson
        assert "Second pass" in lesson
        assert "When you are done" in lesson
        assert "Save notes as text" in lesson

    assert "lab.sh" in single
    assert "lab.ps1" in single
    assert "Alternative: shorter" not in single
    assert "shorter session" in single.lower()
    assert "test-short" in single
    assert "seasonality" in combined


def test_module0_recorded_evidence_is_synchronized():
    import csv
    import json

    module_dir = ROOT / "docs" / "modules" / "00-first-on-call"
    scores = module_dir / "evidence" / "scores.csv"
    summary = module_dir / "evidence" / "summary.json"

    assert (module_dir / "en-US" / "index.html").is_file()
    assert scores.is_file()
    assert summary.is_file()

    with scores.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    data = json.loads(summary.read_text(encoding="utf-8"))

    assert len(rows) == 32
    assert data["detection"]
    windows = {item["window"]: item for item in data["detection"]}
    assert windows["baseline (train)"]["samples"] == 22


def test_starter_notebook_links_to_the_html_lesson_and_report_anatomy():
    import json

    notebook_path = ROOT / "notebooks" / "sre_pca_starter.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    markdown = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell["cell_type"] == "markdown"
    )

    assert "Module 1 HTML lesson 1" in markdown
    assert "Report anatomy" in markdown
    assert "**First pass.**" in markdown
    assert "**Second pass.**" in markdown


def test_chaos_notebook_has_first_and_second_pass_prompts():
    import json

    notebook_path = ROOT / "notebooks" / "module4_chaos_run.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    markdown = "\n".join(
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
        if cell["cell_type"] == "markdown"
    )

    assert "**Learner question:**" in markdown
    assert "**First pass.**" in markdown
    assert "Second pass: return to the bin" in markdown
    assert "Module 4 HTML lesson" in markdown
    assert "Report anatomy" in markdown


def test_module1_shell_and_powershell_commands_are_paired():
    lesson = (
        ROOT / "docs" / "modules" / "01-one-service" / "lesson-1-single-faults.md"
    ).read_text(encoding="utf-8")
    quickstart = (ROOT / "docs" / "start" / "quickstart.md").read_text(encoding="utf-8")

    pairs = (
        ("lab.sh up", "lab.ps1 up"),
        ("lab.sh status", "lab.ps1 status"),
        ("lab.sh load", "lab.ps1 load"),
        ("lab.sh scenario", "lab.ps1 scenario"),
        ("lab.sh analyze", "lab.ps1 analyze"),
        ("lab.sh load-stop", "lab.ps1 load-stop"),
        ("lab.sh down", "lab.ps1 down"),
    )
    for shell, powershell in pairs:
        assert shell in lesson or shell in quickstart, shell
        assert powershell in lesson or powershell in quickstart, powershell


def test_module5_boundary_lessons_and_report_contract_exist():
    module_dir = ROOT / "docs" / "modules" / "05-boundaries"
    required = (
        "README.md",
        "index.html",
        "lesson-1-frozen-boundary.md",
        "lesson-1-frozen-boundary.html",
        "lesson-2-archetypes-diversity.md",
        "lesson-2-archetypes-diversity.html",
        "lesson-3-traffic-profiles.md",
        "lesson-3-traffic-profiles.html",
    )
    for name in required:
        assert (module_dir / name).is_file(), name

    frozen_html = (module_dir / "lesson-1-frozen-boundary.html").read_text(encoding="utf-8")
    archetype_html = (module_dir / "lesson-2-archetypes-diversity.html").read_text(encoding="utf-8")
    for text in (
        "The learner question",
        "Run card",
        "First pass",
        "Choose help",
        "Second pass",
        "Save notes as text",
    ):
        assert text in frozen_html
        assert text in archetype_html

    root = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    module4 = (ROOT / "docs" / "modules" / "04-morning" / "index.html").read_text(encoding="utf-8")
    assert "05-boundaries/index.html" in root
    assert "../05-boundaries/index.html" in module4
    assert "module5_explorer.ipynb" in (module_dir / "README.md").read_text(encoding="utf-8")
    assert "module5_explorer.ipynb" in (module_dir / "index.html").read_text(encoding="utf-8")
    traffic_html = (module_dir / "lesson-3-traffic-profiles.html").read_text(encoding="utf-8")
    traffic_md = (module_dir / "lesson-3-traffic-profiles.md").read_text(encoding="utf-8")
    for profile in ("morning-tide", "morning-spike", "morning-mix-shift", "morning-saturation", "morning-error-storm"):
        assert profile in traffic_html
        assert profile in traffic_md

    schema = (ROOT / "docs" / "reference" / "report-schema.html").read_text(encoding="utf-8")
    for text in (
        "boundary_comparison",
        "frozen_recon_error",
        "refit_recon_error",
        "frozen_status",
        "refit_status",
        "boundary_status_changed",
        "raw_metrics.csv",
        "archetype_scores.csv",
        "diversity.json",
    ):
        assert text in schema

    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for script in ("sre-pca", "sre-archetypes", "sre-chaos-diversity", "sre-build-datasets"):
        assert script in pyproject

    quickstart = (ROOT / "docs" / "start" / "quickstart.md").read_text(encoding="utf-8")
    command_ref = (ROOT / "docs" / "reference" / "commands.md").read_text(encoding="utf-8")
    assert "sre-build-datasets --preset couple-hours" in quickstart
    assert "sre-build-datasets --resume latest" in quickstart
    assert "Dataset batch builder" in command_ref
    assert "--collector-mode remote-write" in quickstart
    assert "--collector-mode federation" in command_ref
    assert "Build once, reuse" in (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "do not need to generate a new run" in (ROOT / "docs" / "start" / "choose-an-experience.md").read_text(encoding="utf-8")
    assert "Parallelism changes calendar time" in (
        ROOT / "docs" / "technology-stack" / "run-and-report-lifecycle.md"
    ).read_text(encoding="utf-8")
    lifecycle = (
        ROOT / "docs" / "technology-stack" / "run-and-report-lifecycle.md"
    ).read_text(encoding="utf-8")
    assert "Ordinary local runs use a run ID" in lifecycle
    assert "Isolated parallel dataset runs use the same descriptive" in lifecycle
