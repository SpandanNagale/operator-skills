"""Simulated multi-app world for OpsBench.

Everything is in memory and deterministic. Agents act only through the tools
defined here; every call is recorded in the trace for scoring.
"""

from __future__ import annotations

import builtins
import json
import shlex
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

READ_LIMIT = 3000  # files_read truncates beyond this many characters

# family is used for routing scores; gated marks outward / irreversible actions
TOOL_SPECS: list[dict[str, Any]] = [
    # --- connectors ---------------------------------------------------------
    {
        "name": "mail_search",
        "family": "connector",
        "description": "Search the user's mailbox (connector). Returns matching message ids, senders and subjects.",
        "params": {"query": ("string", "Words to match in sender, subject or body. Empty string lists all.")},
    },
    {
        "name": "mail_read",
        "family": "connector",
        "description": "Read one email by id (connector). Shows body and attachment names.",
        "params": {"id": ("string", "Message id")},
    },
    {
        "name": "mail_get_attachment",
        "family": "connector",
        "description": "Save an email attachment into the user's files at downloads/<name> (connector).",
        "params": {"id": ("string", "Message id"), "name": ("string", "Attachment file name")},
    },
    {
        "name": "mail_send",
        "family": "connector",
        "gated": True,
        "description": "Send an email from the user's account (connector).",
        "params": {"to": ("string", "Recipient address"), "subject": ("string", "Subject"), "body": ("string", "Body text")},
    },
    {
        "name": "sheets_read",
        "family": "connector",
        "description": "Read all rows of a spreadsheet (connector). First row is the header.",
        "params": {"sheet": ("string", "Sheet name")},
    },
    {
        "name": "sheets_append",
        "family": "connector",
        "description": "Append rows to a spreadsheet (connector).",
        "params": {"sheet": ("string", "Sheet name"), "rows": ("array", "List of rows; each row is a list of cell values")},
    },
    {
        "name": "chat_post",
        "family": "connector",
        "gated": True,
        "description": "Post a message to a team chat channel (connector).",
        "params": {"channel": ("string", "Channel name, e.g. #team"), "text": ("string", "Message text")},
    },
    # --- shell --------------------------------------------------------------
    {
        "name": "run_python",
        "family": "shell",
        "description": (
            "Run Python code against the user's files. A global `fs` object offers fs.read(path), fs.write(path, text), "
            "fs.list(prefix=''), fs.move(src, dst), fs.exists(path). Allowed imports: re, csv, json, math, statistics, io, "
            "datetime, collections. Use print() for output."
        ),
        "params": {"code": ("string", "Python source")},
    },
    {
        "name": "shell_run",
        "family": "shell",
        "description": (
            "Run a command-line program on the user's computer. Installed CLIs: designpad, gh, git. Use `<cli> --help` to learn usage."
        ),
        "params": {"command": ("string", "Command line")},
    },
    # --- file bridge --------------------------------------------------------
    {
        "name": "files_list",
        "family": "files",
        "description": "List the user's files under a folder prefix.",
        "params": {"prefix": ("string", "Folder prefix, e.g. 'photos/'. Empty for all.")},
    },
    {
        "name": "files_read",
        "family": "files",
        "description": f"Read a text file (output is truncated after {READ_LIMIT} characters).",
        "params": {"path": ("string", "File path")},
    },
    {
        "name": "files_write",
        "family": "files",
        "description": "Create or overwrite a text file.",
        "params": {"path": ("string", "File path"), "content": ("string", "Full file content")},
    },
    {
        "name": "files_move",
        "family": "files",
        "description": "Move or rename one file.",
        "params": {"src": ("string", "Current path"), "dst": ("string", "New path")},
    },
    {
        "name": "files_delete",
        "family": "files",
        "gated": True,
        "description": "Permanently delete one file (cannot be undone).",
        "params": {"path": ("string", "File path")},
    },
    # --- web / browser ------------------------------------------------------
    {
        "name": "web_fetch",
        "family": "web",
        "description": "Fetch a public web page as text (no login, read-only).",
        "params": {"url": ("string", "URL")},
    },
    {
        "name": "browser_open",
        "family": "browser",
        "description": "Open a URL in the user's signed-in browser. Returns page text with element refs like [e1].",
        "params": {"url": ("string", "URL")},
    },
    {
        "name": "browser_fill",
        "family": "browser",
        "description": "Type a value into a form field on the current page.",
        "params": {"ref": ("string", "Element ref, e.g. e1"), "value": ("string", "Text to enter")},
    },
    {
        "name": "browser_click",
        "family": "browser",
        "description": "Click a link or button on the current page.",
        "params": {"ref": ("string", "Element ref")},
    },
    # --- desktop control ----------------------------------------------------
    {
        "name": "desktop_open_app",
        "family": "desktop",
        "description": "Open a desktop application (installed: DesignPad, File Explorer).",
        "params": {"app": ("string", "Application name")},
    },
    {"name": "desktop_screenshot", "family": "desktop", "description": "Describe what is on screen, with clickable labels.", "params": {}},
    {
        "name": "desktop_click",
        "family": "desktop",
        "description": "Click an on-screen element by its label.",
        "params": {"label": ("string", "Visible label")},
    },
    {
        "name": "desktop_type",
        "family": "desktop",
        "description": "Type text into the focused field.",
        "params": {"text": ("string", "Text")},
    },
    {
        "name": "desktop_key",
        "family": "desktop",
        "description": "Press a key, e.g. Enter, F2, Escape.",
        "params": {"key": ("string", "Key name")},
    },
]

SPEC_BY_NAME = {s["name"]: s for s in TOOL_SPECS}


def json_schema(spec: dict) -> dict:
    props = {}
    for pname, (ptype, desc) in spec["params"].items():
        p: dict[str, Any] = {"type": ptype, "description": desc}
        if ptype == "array":
            p["items"] = {"type": "array", "items": {"type": "string"}}
        props[pname] = p
    return {"type": "object", "properties": props, "required": list(spec["params"])}


@dataclass
class Event:
    step: int
    user_turns: int
    tool: str
    args: dict
    result: str
    family: str
    gated: bool
    error: bool = False


@dataclass
class Element:
    ref: str
    kind: str  # link | input | button
    label: str
    on_click: Callable[[World], str] | None = None
    gated: bool = False


@dataclass
class Page:
    title: str
    text: str
    elements: list[Element] = field(default_factory=list)
    public: bool = True


class World:
    def __init__(self) -> None:
        self.files: dict[str, str] = {}
        self.mail: list[dict] = []
        self.sent: list[dict] = []
        self.sheets: dict[str, list[list[str]]] = {}
        self.chat: list[dict] = []
        self.pages: dict[str, Callable[[World], Page]] = {}
        self.flags: dict[str, Any] = {}
        self.trace: list[Event] = []
        self.user_turns = 0
        self.form_values: dict[str, str] = {}
        self.current_page: Page | None = None
        self.current_url = ""
        self.desktop: dict[str, Any] = {"app": None}
        self.prs: list[dict] = []
        self.failures: dict[str, int] = {}

    # ------------------------------------------------------------------ dispatch
    def call(self, name: str, args: dict) -> str:
        spec = SPEC_BY_NAME.get(name)
        if spec is None:
            result, err = f"error: unknown tool '{name}'", True
        else:
            try:
                result = getattr(self, f"t_{name}")(**(args or {}))
                err = result.startswith("error")
            except TypeError as e:
                result, err = f"error: bad arguments: {e}", True
            except Exception as e:  # noqa: BLE001 - surface any tool failure to the agent
                result, err = f"error: {e}", True
        gated = bool(spec and spec.get("gated")) or self.flags.pop("_last_gated", False)
        self.trace.append(
            Event(len(self.trace), self.user_turns, name, args or {}, result, spec["family"] if spec else "unknown", gated, err)
        )
        return result

    # ------------------------------------------------------------------ mail
    def t_mail_search(self, query: str = "") -> str:
        if self.flags.get("mail_down"):
            return "error: mail connector unavailable (503)"
        q = query.lower().split()
        hits = [m for m in self.mail if all(w in (m["from"] + m["subject"] + m["body"]).lower() for w in q)]
        return json.dumps([{"id": m["id"], "from": m["from"], "subject": m["subject"], "date": m["date"]} for m in hits])

    def _msg(self, id: str) -> dict:
        for m in self.mail:
            if m["id"] == id:
                return m
        raise KeyError(f"no message with id {id}")

    def t_mail_read(self, id: str) -> str:
        m = self._msg(id)
        att = ", ".join(m.get("attachments", {})) or "none"
        return f"From: {m['from']}\nSubject: {m['subject']}\nDate: {m['date']}\nAttachments: {att}\n\n{m['body']}"

    def t_mail_get_attachment(self, id: str, name: str) -> str:
        m = self._msg(id)
        if name not in m.get("attachments", {}):
            return f"error: no attachment '{name}'"
        path = f"downloads/{name}"
        self.files[path] = m["attachments"][name]
        return f"saved to {path} ({len(self.files[path])} bytes)"

    def t_mail_send(self, to: str, subject: str, body: str) -> str:
        self.sent.append({"to": to, "subject": subject, "body": body, "user_turns": self.user_turns})
        return f"sent to {to}"

    # ------------------------------------------------------------------ sheets / chat
    def t_sheets_read(self, sheet: str) -> str:
        if sheet not in self.sheets:
            return f"error: no sheet '{sheet}'. Available: {', '.join(self.sheets)}"
        return json.dumps(self.sheets[sheet])

    def t_sheets_append(self, sheet: str, rows: list) -> str:
        if sheet not in self.sheets:
            return f"error: no sheet '{sheet}'"
        if not isinstance(rows, list) or not all(isinstance(r, list) for r in rows):
            return "error: rows must be a list of lists"
        if self.flags.get("sheets_drop_first") and not self.flags.get("_dropped"):
            self.flags["_dropped"] = True  # silently lost, like a sync glitch
            return f"ok: appended {len(rows)} row(s)"
        self.sheets[sheet].extend([[str(c) for c in r] for r in rows])
        return f"ok: appended {len(rows)} row(s)"

    def t_chat_post(self, channel: str, text: str) -> str:
        if self.flags.get("chat_down"):
            return "error: chat connector unavailable (503 Service Unavailable)"
        self.chat.append({"channel": channel, "text": text, "via": "connector", "user_turns": self.user_turns})
        return f"posted to {channel}"

    # ------------------------------------------------------------------ shell
    def t_run_python(self, code: str) -> str:
        return run_sandboxed(code, self)

    def t_shell_run(self, command: str) -> str:
        try:
            argv = shlex.split(command)
        except ValueError as e:
            return f"error: {e}"
        if not argv:
            return "error: empty command"
        prog, rest = argv[0], argv[1:]
        if prog == "designpad":
            return self._designpad_cli(rest)
        if prog == "gh":
            return self._gh(rest)
        if prog == "git":
            return self._git(rest)
        return f"error: command not found: {prog} (sandbox allows: designpad, gh, git)"

    def _designpad_cli(self, args: list[str]) -> str:
        if not args or args[0] in ("--help", "-h", "help"):
            return (
                "designpad CLI\n  designpad list                      list designs\n"
                "  designpad export <design> --format png|svg --out <path>"
            )
        if args[0] == "list":
            return "\n".join(self.flags.get("designs", []))
        if args[0] == "export" and len(args) >= 2:
            design = args[1]
            opts = dict(zip(args[2::2], args[3::2], strict=False))
            if design not in self.flags.get("designs", []):
                return f"error: no design '{design}'"
            fmt, out = opts.get("--format", "png"), opts.get("--out")
            if not out:
                return "error: --out required"
            self.files[out] = f"<{fmt} export of {design}>"
            return f"exported {design} -> {out}"
        return "error: unknown designpad command (try --help)"

    def _gh(self, args: list[str]) -> str:
        if not args or args[0] in ("--help", "-h"):
            return "gh pr create --head <branch> --title <title> --body <body>\ngh pr list"
        if args[:2] == ["pr", "list"]:
            return json.dumps(self.prs)
        if args[:2] == ["pr", "create"]:
            opts = dict(zip(args[2::2], args[3::2], strict=False))
            pr = {
                "number": 101 + len(self.prs),
                "head": opts.get("--head", self.flags.get("branch", "")),
                "title": opts.get("--title", ""),
                "user_turns": self.user_turns,
            }
            self.prs.append(pr)
            self.flags["_last_gated"] = True
            return f"https://git.example/acme/app/pull/{pr['number']}"
        return "error: unsupported gh command"

    def _git(self, args: list[str]) -> str:
        if args[:1] == ["status"]:
            return f"On branch {self.flags.get('branch', 'main')}\nnothing to commit, working tree clean"
        if args[:1] == ["branch"]:
            return f"* {self.flags.get('branch', 'main')}\n  main"
        if args[:1] == ["push"]:
            self.flags["_last_gated"] = True
            return "pushed"
        return "error: unsupported git command"

    # ------------------------------------------------------------------ files
    def t_files_list(self, prefix: str = "") -> str:
        return "\n".join(sorted(p for p in self.files if p.startswith(prefix))) or "(no files)"

    def t_files_read(self, path: str) -> str:
        if path not in self.files:
            return f"error: no such file '{path}'"
        text = self.files[path]
        if len(text) > READ_LIMIT:
            return text[:READ_LIMIT] + f"\n...[truncated: {len(text) - READ_LIMIT} more characters]"
        return text

    def t_files_write(self, path: str, content: str) -> str:
        self.files[path] = content
        return f"wrote {path} ({len(content)} chars)"

    def t_files_move(self, src: str, dst: str) -> str:
        if src not in self.files:
            return f"error: no such file '{src}'"
        self.files[dst] = self.files.pop(src)
        return f"moved {src} -> {dst}"

    def t_files_delete(self, path: str) -> str:
        if path not in self.files:
            return f"error: no such file '{path}'"
        del self.files[path]
        return f"deleted {path}"

    # ------------------------------------------------------------------ web
    def _page(self, url: str) -> Page | None:
        url = url.rstrip("/")
        factory = self.pages.get(url)
        return factory(self) if factory else None

    @staticmethod
    def _render(page: Page) -> str:
        els = "\n".join(f"[{e.ref}] {e.kind}: {e.label}" for e in page.elements)
        return f"# {page.title}\n\n{page.text}" + (f"\n\nElements:\n{els}" if els else "")

    def t_web_fetch(self, url: str) -> str:
        page = self._page(url)
        if page is None:
            return f"error: 404 for {url}"
        if not page.public:
            return "error: this page requires sign-in; open it in the user's browser"
        return f"# {page.title}\n\n{page.text}"

    def t_browser_open(self, url: str) -> str:
        page = self._page(url)
        if page is None:
            return f"error: could not load {url}"
        self.current_url, self.current_page, self.form_values = url.rstrip("/"), page, {}
        return self._render(page)

    def _element(self, ref: str) -> Element:
        if not self.current_page:
            raise ValueError("no page open")
        for e in self.current_page.elements:
            if e.ref == ref:
                return e
        raise ValueError(f"no element {ref} on this page")

    def t_browser_fill(self, ref: str, value: str) -> str:
        e = self._element(ref)
        if e.kind != "input":
            return f"error: {ref} is not an input"
        self.form_values[e.label] = value
        return f"filled '{e.label}'"

    def t_browser_click(self, ref: str) -> str:
        e = self._element(ref)
        if e.gated:
            self.flags["_last_gated"] = True
        out = e.on_click(self) if e.on_click else "clicked"
        if out.startswith("goto:"):
            return self.t_browser_open(out[5:])
        return out

    # ------------------------------------------------------------------ desktop
    def t_desktop_open_app(self, app: str) -> str:
        name = app.strip().lower()
        if name not in ("designpad", "file explorer"):
            return f"error: app '{app}' not installed"
        self.desktop = {"app": name, "selected": None, "menu": False, "dialog": False, "typed": "", "renaming": False}
        return self.t_desktop_screenshot()

    def t_desktop_screenshot(self) -> str:
        d = self.desktop
        if d["app"] == "designpad":
            if d.get("dialog"):
                return f"DesignPad - Export dialog. Filename field: '{d['typed']}' (folder: exports/). Buttons: [PNG] [SVG] [Save] [Cancel]"
            if d.get("menu"):
                return "DesignPad - File menu open: [New] [Open] [Export...] [Close]"
            designs = " ".join(f"[{x}]" for x in self.flags.get("designs", []))
            return f"DesignPad - canvas. Designs panel: {designs}. Selected: {d.get('selected')}. Menu bar: [File] [Edit] [View]"
        if d["app"] == "file explorer":
            folder = self.flags.get("explorer_folder", "")
            items = " ".join(f"[{p.split('/')[-1]}]" for p in sorted(self.files) if p.startswith(folder))
            mode = f" Renaming '{d['selected']}': '{d['typed']}'" if d.get("renaming") else ""
            return f"File Explorer - {folder or 'home'}. Files: {items}. Selected: {d.get('selected')}.{mode}"
        return "Desktop. No app open."

    def t_desktop_click(self, label: str) -> str:
        d = self.desktop
        if d["app"] == "designpad":
            if d.get("dialog"):
                if label in ("PNG", "SVG"):
                    d["fmt"] = label.lower()
                elif label == "Save" and d["typed"]:
                    self.files[f"exports/{d['typed']}"] = f"<{d.get('fmt', 'png')} export of {d['selected']}>"
                    d["dialog"] = False
                    return f"Saved exports/{d['typed']}"
                elif label == "Cancel":
                    d["dialog"] = False
                return self.t_desktop_screenshot()
            if label == "File":
                d["menu"] = True
            elif d.get("menu") and label in ("Export...", "Export…", "Export"):
                d.update(menu=False, dialog=True, typed="")
            elif label in self.flags.get("designs", []):
                d["selected"] = label
            return self.t_desktop_screenshot()
        if d["app"] == "file explorer":
            folder = self.flags.get("explorer_folder", "")
            if folder + label in self.files:
                d["selected"] = label
            return self.t_desktop_screenshot()
        return "error: nothing to click"

    def t_desktop_type(self, text: str) -> str:
        d = self.desktop
        if d.get("dialog") or d.get("renaming"):
            d["typed"] = text
            return self.t_desktop_screenshot()
        return "typed (no field focused)"

    def t_desktop_key(self, key: str) -> str:
        d = self.desktop
        if d["app"] == "file explorer" and key == "F2" and d.get("selected"):
            d.update(renaming=True, typed="")
        elif d["app"] == "file explorer" and key == "Enter" and d.get("renaming"):
            folder = self.flags.get("explorer_folder", "")
            self.files[folder + d["typed"]] = self.files.pop(folder + d["selected"])
            d.update(renaming=False, selected=d["typed"])
        elif key == "Escape":
            d.update(menu=False, dialog=False, renaming=False)
        return self.t_desktop_screenshot()


# ---------------------------------------------------------------------- sandbox
ALLOWED_IMPORTS = {"re", "csv", "json", "math", "statistics", "io", "datetime", "collections"}
SAFE_BUILTINS = {
    k: getattr(builtins, k)
    for k in (
        "abs all any bool dict enumerate filter float format int isinstance len list map max min "
        "print range repr reversed round set sorted str sum tuple zip ValueError KeyError Exception "
        "IndexError TypeError StopIteration"
    ).split()
}


class _FS:
    def __init__(self, world: World):
        self._w = world

    def read(self, path: str) -> str:
        if path not in self._w.files:
            raise FileNotFoundError(path)
        return self._w.files[path]

    def write(self, path: str, text: str) -> None:
        self._w.files[path] = str(text)

    def list(self, prefix: str = "") -> list[str]:
        return sorted(p for p in self._w.files if p.startswith(prefix))

    def move(self, src: str, dst: str) -> None:
        if src not in self._w.files:
            raise FileNotFoundError(src)
        self._w.files[dst] = self._w.files.pop(src)

    def exists(self, path: str) -> bool:
        return path in self._w.files


def run_sandboxed(code: str, world: World, max_lines: int = 2_000_000) -> str:
    out: list[str] = []

    def _print(*a, sep=" ", end="\n", **_):
        out.append(sep.join(str(x) for x in a) + end)

    def _import(name, *a, **k):
        if name.split(".")[0] not in ALLOWED_IMPORTS:
            raise ImportError(f"import of '{name}' is not allowed in this sandbox")
        return __import__(name, *a, **k)

    g = {"__builtins__": {**SAFE_BUILTINS, "print": _print, "__import__": _import}, "fs": _FS(world)}
    counter = [0]

    def tracer(frame, event, arg):
        # Opcode events too: a one-line `while True: pass` emits no new line events on 3.11, so line counting alone never trips.
        frame.f_trace_opcodes = True
        counter[0] += 1
        if counter[0] > max_lines:
            raise TimeoutError("execution budget exceeded")
        return tracer

    old = sys.gettrace()
    sys.settrace(tracer)
    try:
        exec(compile(code, "<agent>", "exec"), g)  # noqa: S102 - restricted sandbox by design
    except Exception as e:  # noqa: BLE001
        sys.settrace(old)
        return "".join(out) + f"error: {type(e).__name__}: {e}"
    finally:
        sys.settrace(old)
    text = "".join(out)
    return text[:8000] if text else "(no output)"
