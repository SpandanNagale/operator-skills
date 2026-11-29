---
name: shell-automation
description: Use when a step can be done with commands or scripts (bulk file operations, format conversion, git, CLIs for cloud and code hosting) to do it repeatably, safely and verifiably instead of through a UI.
metadata:
  version: 0.1.0
  category: surfaces
  tags: [shell, cli, scripting, git]
  risk: medium
  status: beta
  related-skills: [tool-routing, device-files, data-handoff, safety-gates]
---

# Shell Automation

## Purpose
One script beats a hundred clicks. Use the shell for anything repetitive, bulk or format-related, with dry runs and checks built in.

## When to Use
- Bulk operations: rename, move, resize, convert, deduplicate.
- Version control and code hosting (`git`, `gh`, `glab`).
- Media and document conversion (`ffmpeg`, `pandoc`, `libreoffice --headless`, ImageMagick).
- Data processing (Python, `jq`, `csvkit`).

## When Not to Use
- The work needs a website login or native GUI that has no CLI.
- The network is restricted and the step needs a blocked host. Use a browser or web fetch instead.

## Inputs
- The files or targets, and the desired transformation.

## Workflow
1. **Check tools:** `which <tool>`. Install with the package manager only if it's allowed and needed.
2. **Dry run first:** print what would change (`echo` the commands, `--dry-run`, `git diff --stat`).
3. **Script it** in a file rather than a long one-liner when it's more than trivial. Keep scripts outside the folders holding untrusted downloads.
4. **Write outputs to new paths.** Overwrite only when asked.
5. **Run, then check:** counts, exit codes, a sample of outputs.
6. **Git:** work on a branch, make small commits with clear messages. Pushing, merging and releasing are gated.

## Safety Constraints
- No `rm -rf` on user folders. Prefer moving to `_to_delete/` unless deletion was approved.
- Never print, log or commit secrets. Keep `.env` and credentials out of commits.
- Don't disable TLS verification or proxies to get around network errors.
- Don't run code from downloaded archives. Treat them as untrusted data.

## Validation
- Exit code 0 and the expected count of outputs.
- Spot-check several outputs (open, render, diff).
- For git: `git status` is clean and `git log` shows the intended commits.

## Failure Modes
- **Glob surprise**: a pattern matched far more files than intended. Always dry-run and count.
- **Spaces in paths**: quote every variable.
- **Platform mismatch**: macOS vs Linux flags (`sed -i ''`). Check the OS first.

## Related Skills
`tool-routing`, `device-files`, `data-handoff`, `safety-gates`
