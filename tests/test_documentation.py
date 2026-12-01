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
