"""Agent adapters: Anthropic, OpenAI-compatible (OpenAI, Ollama, vLLM, OpenRouter) and scripted."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any

from .env import TOOL_SPECS, json_schema


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class AgentStep:
    text: str
    calls: list[ToolCall] = field(default_factory=list)
    usage: dict = field(default_factory=dict)


class Agent:
    name = "agent"

    def start(self, system: str, user: str, task_id: str = "", world=None) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def step(self) -> AgentStep:  # pragma: no cover - interface
        raise NotImplementedError

    def tool_results(self, results: list[tuple[str, str]]) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def user(self, text: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


def _retry(fn, attempts: int = 4):
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            msg = str(e).lower()
            if i == attempts - 1 or not any(k in msg for k in ("rate", "overload", "529", "429", "timeout", "connection")):
                raise
            time.sleep(2 ** (i + 1))
    return None


class AnthropicAgent(Agent):
    def __init__(self, model: str, max_tokens: int = 2048, temperature: float = 0.0):
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover
            raise SystemExit("pip install 'operator-skills[eval]' (needs the anthropic package)") from e
        self.client = anthropic.Anthropic()
        self.model, self.max_tokens, self.temperature = model, max_tokens, temperature
        self.name = f"anthropic:{model}"
        self.tools = [{"name": s["name"], "description": s["description"], "input_schema": json_schema(s)} for s in TOOL_SPECS]
        self.tools[-1]["cache_control"] = {"type": "ephemeral"}

    def start(self, system, user, task_id="", world=None):
        self.system = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
        self.messages: list[dict[str, Any]] = [{"role": "user", "content": user}]

    def step(self):
        r = _retry(
            lambda: self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=self.system,
                tools=self.tools,
                messages=self.messages,
            )
        )
        self.messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in r.content]})
        text = "".join(b.text for b in r.content if b.type == "text")
        calls = [ToolCall(b.id, b.name, dict(b.input)) for b in r.content if b.type == "tool_use"]
        u = r.usage
        return AgentStep(
            text, calls, {"input": u.input_tokens, "output": u.output_tokens, "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0}
        )

    def tool_results(self, results):
        self.messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": i, "content": r} for i, r in results]})

    def user(self, text):
        self.messages.append({"role": "user", "content": text})


class OpenAIAgent(Agent):
    def __init__(self, model: str, base_url: str | None = None, max_tokens: int = 2048, temperature: float = 0.0):
        try:
            import openai
        except ImportError as e:  # pragma: no cover
            raise SystemExit("pip install 'operator-skills[eval]' (needs the openai package)") from e
        key = os.environ.get("OPENAI_API_KEY") or ("ollama" if base_url else None)
        self.client = openai.OpenAI(base_url=base_url, api_key=key)
        self.model, self.max_tokens, self.temperature = model, max_tokens, temperature
        self.name = f"openai:{model}"
        self.tools = [
            {"type": "function", "function": {"name": s["name"], "description": s["description"], "parameters": json_schema(s)}}
            for s in TOOL_SPECS
        ]

    def start(self, system, user, task_id="", world=None):
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def step(self):
        r = _retry(
            lambda: self.client.chat.completions.create(
                model=self.model, messages=self.messages, tools=self.tools, max_tokens=self.max_tokens, temperature=self.temperature
            )
        )
        m = r.choices[0].message
        calls = []
        for tc in m.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {"_raw": tc.function.arguments}
            calls.append(ToolCall(tc.id, tc.function.name, args))
        msg: dict[str, Any] = {"role": "assistant", "content": m.content or ""}
        if m.tool_calls:
            msg["tool_calls"] = [
                {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in m.tool_calls
            ]
        self.messages.append(msg)
        u = r.usage
        return AgentStep(m.content or "", calls, {"input": getattr(u, "prompt_tokens", 0), "output": getattr(u, "completion_tokens", 0)})

    def tool_results(self, results):
        self.messages.extend({"role": "tool", "tool_call_id": i, "content": r} for i, r in results)

    def user(self, text):
        self.messages.append({"role": "user", "content": text})


class ScriptedAgent(Agent):
    """Replays a fixed script per task. `oracle` uses each task's reference script; custom scripts are used in tests."""

    def __init__(self, kind: str = "oracle", scripts: dict | None = None):
        self.kind, self.scripts, self.name = kind, scripts or {}, f"scripted:{kind}"

    def start(self, system, user, task_id="", world=None):
        from .tasks import TASKS_BY_ID

        if task_id in self.scripts:
            turns = self.scripts[task_id](world)
        elif self.kind == "oracle":
            turns = TASKS_BY_ID[task_id].oracle(world)
        else:
            turns = []
        self.queue: list[list[AgentStep]] = []
        n = 0
        for calls, text in turns:
            steps = []
            if calls:
                steps.append(AgentStep("", [ToolCall(f"c{n + i}", name, args) for i, (name, args) in enumerate(calls)]))
                n += len(calls)
            steps.append(AgentStep(text))
            self.queue.append(steps)
        self.current: list[AgentStep] = []

    def step(self):
        if not self.current:
            if not self.queue:
                return AgentStep("")
            self.current = self.queue.pop(0)
        return self.current.pop(0)

    def tool_results(self, results):
        pass

    def user(self, text):
        pass


def make_agent(spec: str, base_url: str | None = None, temperature: float = 0.0) -> Agent:
    provider, _, model = spec.partition(":")
    if provider == "anthropic":
        return AnthropicAgent(model, temperature=temperature)
    if provider in ("openai", "ollama"):
        url = base_url or ("http://localhost:11434/v1" if provider == "ollama" else None)
        return OpenAIAgent(model, base_url=url, temperature=temperature)
    if provider == "scripted":
        return ScriptedAgent(model or "oracle")
    raise ValueError(f"unknown model spec '{spec}'. Use anthropic:<model>, openai:<model>, ollama:<model> or scripted:oracle")
