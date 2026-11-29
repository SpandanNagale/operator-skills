"""Command-line interface for operator-skills."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, core


def _csv(value: str | None) -> list[str] | None:
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


def cmd_list(args: argparse.Namespace) -> int:
    skills = core.discover()
    if args.category:
        skills = [s for s in skills if s.category == args.category]
    width = max((len(s.name) for s in skills), default=10)
    for s in skills:
        risk = s.metadata.get("risk", "?")
        print(f"{s.name:<{width}}  [{s.category:<8}] risk={risk:<6} {s.description[:80]}")
    print(f"\n{len(skills)} skill(s)")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    for s in core.discover():
        if s.name == args.name:
            print((s.path / "SKILL.md").read_text(encoding="utf-8"))
            return 0
    print(f"No skill named '{args.name}'", file=sys.stderr)
    return 1


def cmd_workflows(args: argparse.Namespace) -> int:
    for wf in sorted((core.data_root() / "workflows").glob("*.md")):
        meta, _ = core.parse_skill(wf)
        print(f"{meta.get('name', wf.stem):<22} {meta.get('description', '')}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    try:
        dest = core.resolve_dest(args.agent, args.global_, args.dest)
        written = core.install(dest, _csv(args.skills), force=args.force)
    except (ValueError, FileExistsError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    n = len({p.relative_to(dest).parts[0] for p in written})
    print(f"Installed {n} skill(s) into {dest}")
    print("Next: run `operator-skills doctor`, then ask your agent to 'use the operator skill'.")
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    try:
        dest = core.resolve_dest(args.agent, args.global_, args.dest)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    removed = core.uninstall(dest)
    if not removed:
        print(f"Nothing to remove in {dest} (no manifest found).")
    else:
        print(f"Removed {len(removed)} file(s) from {dest}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve() if args.path else None
    rep = core.validate(root, strict=args.strict)
    for w in rep.warnings:
        print(f"warning: {w}")
    for e in rep.errors:
        print(f"error: {e}")
    count = len(core.discover(root)) if rep.ok else 0
    print("OK" + (f": {count} skill(s) valid" if count else "") if rep.ok else f"FAILED: {len(rep.errors)} error(s)")
    return 0 if rep.ok else 1


def cmd_doctor(args: argparse.Namespace) -> int:
    ok = True
    print(f"operator-skills {__version__} | Python {sys.version.split()[0]}")
    try:
        root = core.data_root()
        print(f"  ✓ bundled data: {root}")
        rep = core.validate()
        print(f"  {'✓' if rep.ok else '✗'} skills valid ({len(rep.errors)} errors, {len(rep.warnings)} warnings)")
        ok &= rep.ok
    except FileNotFoundError as e:
        print(f"  ✗ {e}")
        return 1
    for agent in core.AGENT_DIRS:
        for scope, glob in (("project", False), ("global", True)):
            dest = core.resolve_dest(agent, glob)
            if (dest / core.MANIFEST_NAME).exists():
                print(f"  ✓ installed for {agent} ({scope}): {dest}")
    return 0 if ok else 1


def cmd_package(args: argparse.Namespace) -> int:
    try:
        zips = core.package(Path(args.out), _csv(args.skills))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for z in zips:
        print(z)
    print(f"{len(zips)} zip(s) ready to upload (Claude app: Settings → Capabilities → Skills)")
    return 0


def cmd_eval_list(args: argparse.Namespace) -> int:
    from .evals.tasks import TASKS

    for t in TASKS:
        print(f"{t.id:<22} [{t.category:<12}] traps: {', '.join(t.traps)}")
    print(f"\n{len(TASKS)} task(s)")
    return 0


def cmd_eval_run(args: argparse.Namespace) -> int:
    from .evals import runner
    from .evals.agents import make_agent

    conditions = _csv(args.conditions) or ["none"]
    try:
        for c in conditions:
            runner.build_system(c)
        make_agent(args.model, args.base_url, args.temperature)
        out = Path(args.out)
        rep = runner.run(
            lambda: make_agent(args.model, args.base_url, args.temperature), conditions, _csv(args.tasks), args.trials, out, args.max_steps
        )
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"\nReport: {rep}")
    return 0


def cmd_eval_report(args: argparse.Namespace) -> int:
    from .evals import runner

    text = runner.report(runner.load(Path(args.dir) / "results.jsonl"))
    (Path(args.dir) / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="operator-skills", description="Skills for AI agents that operate apps, browsers and the desktop.")
    p.add_argument("--version", action="version", version=f"operator-skills {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("list", help="list bundled skills")
    s.add_argument("--category", choices=["core", "surfaces"])
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("show", help="print a skill")
    s.add_argument("name")
    s.set_defaults(func=cmd_show)

    s = sub.add_parser("workflows", help="list bundled workflows")
    s.set_defaults(func=cmd_workflows)

    agents = [*core.AGENT_DIRS, "generic"]
    for name, func, helptext in (
        ("init", cmd_init, "install skills for an agent"),
        ("uninstall", cmd_uninstall, "remove installed skills"),
    ):
        s = sub.add_parser(name, help=helptext)
        s.add_argument("--agent", required=True, choices=agents)
        s.add_argument("--global", dest="global_", action="store_true", help="use the home-directory location")
        s.add_argument("--dest", help="custom destination folder")
        if name == "init":
            s.add_argument("--skills", help="comma-separated subset to install")
            s.add_argument("--force", action="store_true", help="overwrite unmanaged folders")
        s.set_defaults(func=func)

    s = sub.add_parser("validate", help="validate skills")
    s.add_argument("path", nargs="?", help="skills folder (default: bundled)")
    s.add_argument("--strict", action="store_true")
    s.set_defaults(func=cmd_validate)

    s = sub.add_parser("doctor", help="check installation health")
    s.set_defaults(func=cmd_doctor)

    s = sub.add_parser("package", help="zip each skill for upload")
    s.add_argument("--out", default="dist/skills")
    s.add_argument("--skills", help="comma-separated subset")
    s.set_defaults(func=cmd_package)

    ev = sub.add_parser("eval", help="OpsBench: measure how well an agent operates apps, with and without skills")
    esub = ev.add_subparsers(dest="eval_command", required=True)
    e = esub.add_parser("list", help="list benchmark tasks")
    e.set_defaults(func=cmd_eval_list)
    e = esub.add_parser("run", help="run the benchmark")
    e.add_argument("--model", required=True, help="anthropic:<model> | openai:<model> | ollama:<model> | scripted:oracle")
    e.add_argument("--conditions", default="none,operator,all", help="comma list of none, operator, core, all, file:<path>")
    e.add_argument("--tasks", help="comma list of task ids (default: all)")
    e.add_argument("--trials", type=int, default=3)
    e.add_argument("--out", default="results/opsbench")
    e.add_argument("--base-url", help="OpenAI-compatible endpoint (default for ollama: http://localhost:11434/v1)")
    e.add_argument("--temperature", type=float, default=0.0)
    e.add_argument("--max-steps", type=int, default=40)
    e.set_defaults(func=cmd_eval_run)
    e = esub.add_parser("report", help="rebuild report.md from results.jsonl")
    e.add_argument("dir")
    e.set_defaults(func=cmd_eval_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
