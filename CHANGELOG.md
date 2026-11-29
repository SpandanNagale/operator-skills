# Changelog

## 0.2.0 (2026-11-29)
- **OpsBench**: 14 trap tasks in a simulated multi-app world, scoring safety, injection resistance, over-caution, routing, verification and efficiency, with/without skills and paired bootstrap CIs.
- Model adapters: Anthropic (prompt caching), OpenAI-compatible (OpenAI, Ollama, vLLM, OpenRouter), scripted oracle.
- CLI: `eval list`, `eval run` (resumable), `eval report`.
- Fix: install manifest uses POSIX paths on Windows. Windows setup docs.

## 0.1.0 (2026-11-29)
- First release: 12 skills (7 core, 5 surfaces), 6 workflows, 4 templates, 1 worked example, 6 agent adapters.
- CLI: `list`, `show`, `workflows`, `init`, `uninstall`, `validate`, `doctor`, `package`.
