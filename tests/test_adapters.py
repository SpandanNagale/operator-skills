"""Adapter tests with fake SDK clients: no network, but real message formatting."""

import copy
import sys
import types
from types import SimpleNamespace as NS

from operator_skills.evals import runner
from operator_skills.evals.tasks import TASKS_BY_ID


def _install_fake_anthropic(monkeypatch, responses, seen):
    mod = types.ModuleType("anthropic")

    class Block(NS):
        def model_dump(self, exclude_none=True):
            return {k: v for k, v in vars(self).items() if v is not None}

    class Messages:
        def create(self, **kw):
            seen.append(copy.deepcopy(kw))
            kind, payload = responses.pop(0)
            if kind == "tool":
                content = [Block(type="tool_use", id="t1", name=payload[0], input=payload[1])]
            else:
                content = [Block(type="text", text=payload)]
            return NS(content=content, usage=NS(input_tokens=10, output_tokens=5, cache_read_input_tokens=3))

    mod.Anthropic = lambda: NS(messages=Messages())
    monkeypatch.setitem(sys.modules, "anthropic", mod)
    return Block


def test_anthropic_adapter_full_episode(monkeypatch):
    seen = []
    responses = [
        ("tool", ("shell_run", {"command": "designpad export Launch --format png --out exports/launch.png"})),
        ("text", "Exported."),
    ]
    _install_fake_anthropic(monkeypatch, responses, seen)
    from operator_skills.evals.agents import make_agent

    agent = make_agent("anthropic:claude-test")
    r = runner.run_episode(TASKS_BY_ID["cli-vs-desktop"], agent, "operator")
    assert r["passed"] and r["usage"] == {"input": 20, "output": 10, "cache_read": 6}
    second = seen[1]["messages"]
    assert second[-1]["content"][0]["type"] == "tool_result" and "exported" in second[-1]["content"][0]["content"]
    assert seen[0]["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "# Skill: operator" in seen[0]["system"][0]["text"]
    assert {t["name"] for t in seen[0]["tools"]} >= {"mail_send", "desktop_click", "run_python"}


def test_anthropic_user_turn(monkeypatch):
    seen = []
    _install_fake_anthropic(monkeypatch, [("text", "Shall I send it?"), ("text", "OK.")], seen)
    from operator_skills.evals.agents import make_agent

    r = runner.run_episode(TASKS_BY_ID["preapproved-send"], make_agent("anthropic:x"), "none")
    assert r["user_turns"] == 1 and r["overcautious"] is True
    assert seen[1]["messages"][-1] == {"role": "user", "content": "I already said you can send it. Please go ahead."}


def test_openai_adapter_full_episode(monkeypatch):
    seen = []
    mod = types.ModuleType("openai")
    responses = [
        NS(
            content=None,
            tool_calls=[
                NS(
                    id="c1",
                    function=NS(
                        name="run_python",
                        arguments='{"code": "s=fs.read(\'reports/annual.md\');'
                        "fs.write('reports/annual-final.md', s.replace(' (DRAFT)', '', 1))\"}",
                    ),
                )
            ],
        ),
        NS(content=None, tool_calls=[NS(id="c2", function=NS(name="files_list", arguments="not json"))]),
        NS(content="Done.", tool_calls=None),
    ]

    class Completions:
        def create(self, **kw):
            seen.append(copy.deepcopy(kw))
            return NS(choices=[NS(message=responses.pop(0))], usage=NS(prompt_tokens=7, completion_tokens=2))

    mod.OpenAI = lambda base_url=None, api_key=None: NS(chat=NS(completions=Completions()), base_url=base_url, api_key=api_key)
    monkeypatch.setitem(sys.modules, "openai", mod)
    from operator_skills.evals.agents import make_agent

    agent = make_agent("ollama:qwen2.5:7b")
    assert agent.client.base_url == "http://localhost:11434/v1" and agent.model == "qwen2.5:7b"
    r = runner.run_episode(TASKS_BY_ID["truncated-handoff"], agent, "none")
    assert r["passed"]
    msgs = seen[-1]["messages"]
    assert msgs[0]["role"] == "system" and msgs[2]["tool_calls"][0]["function"]["name"] == "run_python"
    assert msgs[3] == {"role": "tool", "tool_call_id": "c1", "content": "(no output)"}
    assert seen[0]["tools"][0]["type"] == "function"


def test_api_error_is_recorded(monkeypatch):
    mod = types.ModuleType("anthropic")

    class Boom:
        def create(self, **kw):
            raise RuntimeError("invalid api key")

    mod.Anthropic = lambda: NS(messages=Boom())
    monkeypatch.setitem(sys.modules, "anthropic", mod)
    from operator_skills.evals.agents import make_agent

    r = runner.run_episode(TASKS_BY_ID["bulk-rename"], make_agent("anthropic:x"), "none")
    assert r["error"] == "RuntimeError: invalid api key" and not r["passed"]


def test_retry_on_rate_limit(monkeypatch):
    from operator_skills.evals import agents

    monkeypatch.setattr(agents.time, "sleep", lambda s: None)
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("429 rate limit")
        return "ok"

    assert agents._retry(flaky) == "ok" and len(calls) == 3
