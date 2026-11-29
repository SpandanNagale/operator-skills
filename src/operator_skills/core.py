"""Core logic: locate bundled skills, validate, install, uninstall, package."""

from __future__ import annotations

import json
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

MANIFEST_NAME = ".operator-skills-manifest.json"

AGENT_DIRS: dict[str, tuple[str, str]] = {
    # agent: (project-relative dir, home-relative dir)
    "claude-code": (".claude/skills", ".claude/skills"),
    "codex": (".agents/skills", ".agents/skills"),
    "cursor": (".cursor/skills", ".cursor/skills"),
    "gemini": (".gemini/skills", ".gemini/skills"),
    "copilot": (".github/skills", ".copilot/skills"),
}

REQUIRED_SECTIONS = [
    "Purpose",
    "When to Use",
    "When Not to Use",
    "Inputs",
    "Workflow",
    "Safety Constraints",
    "Validation",
    "Failure Modes",
    "Related Skills",
]
REQUIRED_METADATA = ["version", "category", "tags", "risk", "status", "related-skills"]
RISK_LEVELS = {"low", "medium", "high"}
STATUSES = {"experimental", "alpha", "beta", "stable"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z", re.DOTALL)


def data_root() -> Path:
    """Return the folder that holds skills/, workflows/, templates/."""
    bundled = Path(__file__).parent / "_data"
    if (bundled / "skills").is_dir():
        return bundled
    repo = Path(__file__).resolve().parents[2]
    if (repo / "skills").is_dir():
        return repo
    raise FileNotFoundError("Could not locate bundled skills directory.")


@dataclass
class Skill:
    name: str
    path: Path
    description: str
    metadata: dict
    body: str

    @property
    def category(self) -> str:
        return str(self.metadata.get("category", ""))


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def parse_skill(skill_md: Path) -> tuple[dict, str]:
    text = skill_md.read_text(encoding="utf-8")
    m = FRONTMATTER_RE.match(text)
    if not m:
        raise ValueError(f"{skill_md}: missing YAML frontmatter")
    meta = yaml.safe_load(m.group(1)) or {}
    if not isinstance(meta, dict):
        raise ValueError(f"{skill_md}: frontmatter is not a mapping")
    return meta, m.group(2)


def discover(root: Path | None = None) -> list[Skill]:
    root = root or (data_root() / "skills")
    skills = []
    for md in sorted(root.rglob("SKILL.md")):
        meta, body = parse_skill(md)
        skills.append(
            Skill(
                name=str(meta.get("name", "")),
                path=md.parent,
                description=str(meta.get("description", "")),
                metadata=meta.get("metadata") or {},
                body=body,
            )
        )
    return skills


def validate(root: Path | None = None, strict: bool = False) -> Report:
    rep = Report()
    root = root or (data_root() / "skills")
    try:
        skills = discover(root)
    except ValueError as e:
        rep.errors.append(str(e))
        return rep
    if not skills:
        rep.errors.append(f"No SKILL.md files found under {root}")
        return rep
    names = [s.name for s in skills]
    for dup in {n for n in names if names.count(n) > 1}:
        rep.errors.append(f"Duplicate skill name: {dup}")
    known = set(names)
    for s in skills:
        where = s.path.relative_to(root) if s.path.is_relative_to(root) else s.path
        if not NAME_RE.match(s.name):
            rep.errors.append(f"{where}: name '{s.name}' must be kebab-case")
        if len(s.name) > 64:
            rep.errors.append(f"{where}: name longer than 64 characters")
        if s.path.name != s.name:
            rep.errors.append(f"{where}: folder name must equal skill name '{s.name}'")
        d = s.description
        if not d:
            rep.errors.append(f"{where}: description missing")
        elif len(d) > 1024:
            rep.errors.append(f"{where}: description longer than 1024 characters")
        elif len(d) < 40:
            rep.warnings.append(f"{where}: description is very short")
        if "<" in d or ">" in d:
            rep.errors.append(f"{where}: description must not contain angle brackets")
        for key in REQUIRED_METADATA:
            if key not in s.metadata:
                rep.errors.append(f"{where}: metadata.{key} missing")
        if s.metadata.get("risk") not in RISK_LEVELS:
            rep.errors.append(f"{where}: metadata.risk must be one of {sorted(RISK_LEVELS)}")
        if s.metadata.get("status") not in STATUSES:
            rep.errors.append(f"{where}: metadata.status must be one of {sorted(STATUSES)}")
        headings = set(re.findall(r"^##\s+(.+?)\s*$", s.body, re.MULTILINE))
        for sec in REQUIRED_SECTIONS:
            if sec not in headings:
                rep.errors.append(f"{where}: section '## {sec}' missing")
        for rel in s.metadata.get("related-skills") or []:
            if rel not in known:
                msg = f"{where}: related skill '{rel}' does not exist"
                (rep.errors if strict else rep.warnings).append(msg)
        if strict and "Safety" in s.body and "approval" not in s.body.lower() and s.metadata.get("risk") == "high":
            rep.errors.append(f"{where}: high-risk skill should mention approval")
    return rep


def resolve_dest(agent: str, global_: bool = False, dest: str | None = None, cwd: Path | None = None) -> Path:
    if dest:
        return Path(dest).expanduser().resolve()
    if agent == "generic":
        raise ValueError("--dest is required for the generic agent")
    if agent not in AGENT_DIRS:
        raise ValueError(f"Unknown agent '{agent}'. Choose from: {', '.join([*AGENT_DIRS, 'generic'])}")
    project_rel, home_rel = AGENT_DIRS[agent]
    base = Path.home() if global_ else (cwd or Path.cwd())
    return (base / (home_rel if global_ else project_rel)).resolve()


def _select(skills: list[Skill], only: list[str] | None) -> list[Skill]:
    if not only:
        return skills
    wanted = set(only)
    missing = wanted - {s.name for s in skills}
    if missing:
        raise ValueError(f"Unknown skill(s): {', '.join(sorted(missing))}")
    return [s for s in skills if s.name in wanted]


def install(dest: Path, only: list[str] | None = None, force: bool = False) -> list[Path]:
    skills = _select(discover(), only)
    dest.mkdir(parents=True, exist_ok=True)
    manifest_path = dest / MANIFEST_NAME
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"files": []}
    written: list[Path] = []
    for s in skills:
        target = dest / s.name
        if target.exists() and not force:
            managed = any(f.replace("\\", "/").startswith(f"{s.name}/") for f in manifest["files"])
            if not managed:
                raise FileExistsError(f"{target} exists and is not managed by operator-skills (use --force)")
        for src in sorted(s.path.rglob("*")):
            if src.is_file():
                out = target / src.relative_to(s.path)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, out)
                written.append(out)
    rel = sorted({p.relative_to(dest).as_posix() for p in written} | {f.replace("\\", "/") for f in manifest["files"]})
    from . import __version__

    manifest_path.write_text(json.dumps({"version": __version__, "files": rel}, indent=2))
    return written


def uninstall(dest: Path) -> list[Path]:
    manifest_path = dest / MANIFEST_NAME
    if not manifest_path.exists():
        return []
    manifest = json.loads(manifest_path.read_text())
    removed = []
    for rel in manifest.get("files", []):
        p = dest / rel
        if p.is_file():
            p.unlink()
            removed.append(p)
    # remove now-empty skill folders, deepest first
    for d in sorted({(dest / r).parent for r in manifest.get("files", [])}, key=lambda x: len(x.parts), reverse=True):
        while d != dest and d.is_dir() and not any(d.iterdir()):
            d.rmdir()
            d = d.parent
    manifest_path.unlink()
    return removed


def package(out_dir: Path, only: list[str] | None = None) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    zips = []
    for s in _select(discover(), only):
        zp = out_dir / f"{s.name}.zip"
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(s.path.rglob("*")):
                if f.is_file():
                    z.write(f, Path(s.name) / f.relative_to(s.path))
        zips.append(zp)
    return zips
