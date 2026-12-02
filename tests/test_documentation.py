"""Consistency checks for learner-facing documentation."""

import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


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

    for lesson in (single, combined):
        assert "## The question" in lesson
        assert "## Run card" in lesson
        assert "## 4. First pass" in lesson or "### First pass: observe and ask" in lesson
        assert re.search(r"^#{2,4} .*Second pass:", lesson, re.MULTILINE)
        assert "## When you are done" in lesson


def test_module1_learner_walkthrough_is_complete():
    walkthrough = (ROOT / "docs" / "start" / "learner-walkthrough.md").read_text(encoding="utf-8")

    assert "## 1. First pass: observe" in walkthrough
    assert "## 3. Choose help only for the question" in walkthrough
    assert "## 4. Second pass: revisit" in walkthrough
    assert "## 5. Verify the explanation" in walkthrough
    assert "UTC run ID" in walkthrough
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

        for lesson in sorted(module_dir.glob("lesson-*.md")):
            text = lesson.read_text(encoding="utf-8")
            assert "## The learner question" in text, str(lesson.relative_to(ROOT))
            assert "## Run card" in text, str(lesson.relative_to(ROOT))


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
