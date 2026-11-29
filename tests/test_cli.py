import json
import zipfile

import pytest

from operator_skills import cli, core


def run(*args):
    return cli.main(list(args))


def test_list_and_show(capsys):
    assert run("list") == 0
    assert "12 skill(s)" in capsys.readouterr().out
    assert run("list", "--category", "surfaces") == 0
    assert "5 skill(s)" in capsys.readouterr().out
    assert run("show", "operator") == 0
    assert "# Operator" in capsys.readouterr().out
    assert run("show", "nope") == 1


def test_workflows(capsys):
    assert run("workflows") == 0
    assert "code-to-pr" in capsys.readouterr().out


def test_init_uninstall_roundtrip(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".claude/skills/mine").mkdir(parents=True)
    (tmp_path / ".claude/skills/mine/SKILL.md").write_text("user skill")
    assert run("init", "--agent", "claude-code") == 0
    dest = tmp_path / ".claude/skills"
    assert (dest / "operator/SKILL.md").exists()
    manifest = json.loads((dest / core.MANIFEST_NAME).read_text())
    assert "operator/SKILL.md" in manifest["files"]
    assert all("\\" not in f for f in manifest["files"])
    # re-install is idempotent
    assert run("init", "--agent", "claude-code") == 0
    assert run("uninstall", "--agent", "claude-code") == 0
    assert not (dest / "operator").exists()
    assert (dest / "mine/SKILL.md").read_text() == "user skill"  # untouched
    assert run("uninstall", "--agent", "claude-code") == 0  # nothing left, still fine


def test_init_subset_and_conflict(tmp_path):
    dest = tmp_path / "out"
    assert run("init", "--agent", "generic", "--dest", str(dest), "--skills", "operator,safety-gates") == 0
    assert sorted(p.name for p in dest.iterdir() if p.is_dir()) == ["operator", "safety-gates"]
    conflict = tmp_path / "c"
    (conflict / "operator").mkdir(parents=True)
    assert run("init", "--agent", "generic", "--dest", str(conflict)) == 2
    assert run("init", "--agent", "generic", "--dest", str(conflict), "--force") == 0
    assert run("init", "--agent", "generic", "--dest", str(dest), "--skills", "ghost") == 2


def test_generic_requires_dest():
    assert run("init", "--agent", "generic") == 2
    assert run("uninstall", "--agent", "generic") == 2


def test_global_dest(tmp_path, monkeypatch):
    monkeypatch.setattr(core.Path, "home", classmethod(lambda cls: tmp_path))
    assert core.resolve_dest("codex", global_=True) == (tmp_path / ".agents/skills").resolve()
    with pytest.raises(ValueError):
        core.resolve_dest("unknown")


def test_package(tmp_path, capsys):
    assert run("package", "--out", str(tmp_path)) == 0
    zips = list(tmp_path.glob("*.zip"))
    assert len(zips) == 12
    with zipfile.ZipFile(tmp_path / "operator.zip") as z:
        assert "operator/SKILL.md" in z.namelist()
    assert run("package", "--out", str(tmp_path), "--skills", "ghost") == 2


def test_validate_and_doctor(capsys, tmp_path):
    assert run("validate", "--strict") == 0
    assert "OK: 12 skill(s) valid" in capsys.readouterr().out
    assert run("validate", str(tmp_path)) == 1
    assert run("doctor") == 0
