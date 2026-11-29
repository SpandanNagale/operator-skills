from pathlib import Path

import pytest

from operator_skills import core

ROOT = Path(__file__).resolve().parents[1]


def test_bundled_skills_validate_strict():
    rep = core.validate(strict=True)
    assert rep.ok, rep.errors
    assert not rep.warnings, rep.warnings


def test_expected_skills_present():
    names = {s.name for s in core.discover()}
    assert {"operator", "tool-routing", "safety-gates", "browser-automation", "desktop-control"} <= names
    assert len(names) == 12


@pytest.mark.parametrize("skill", core.discover(), ids=lambda s: s.name)
def test_high_risk_skills_reference_safety(skill):
    if skill.metadata["risk"] == "high":
        assert "safety-gates" in skill.body or skill.name == "safety-gates"


def test_workflows_reference_real_skills():
    names = {s.name for s in core.discover()}
    for wf in (ROOT / "workflows").glob("*.md"):
        meta, _ = core.parse_skill(wf)
        assert set(meta["skills"]) <= names, wf


def _write_skill(root: Path, name: str, front: str, body: str):
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\n{front}\n---\n{body}")


def test_validate_catches_problems(tmp_path):
    _write_skill(tmp_path, "Bad_Name", "name: Bad_Name\ndescription: short <x>", "# x\n## Purpose\n")
    rep = core.validate(tmp_path, strict=True)
    joined = "\n".join(rep.errors)
    assert "kebab-case" in joined
    assert "angle brackets" in joined
    assert "metadata.risk" in joined
    assert "When Not to Use" in joined


def test_validate_missing_frontmatter(tmp_path):
    d = tmp_path / "x"
    d.mkdir()
    (d / "SKILL.md").write_text("no frontmatter")
    assert not core.validate(tmp_path).ok


def test_validate_empty(tmp_path):
    assert not core.validate(tmp_path).ok
