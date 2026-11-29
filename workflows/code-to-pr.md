---
name: code-to-pr
description: Make a code change, run tests, open a pull request and announce it to the team.
skills: [operator, shell-automation, connectors-mcp, safety-gates, verification]
---

# Workflow: Code Change → Tests → PR → Announcement

| # | Step | Rung | Output | Gate |
|---|---|---|---|---|
| 1 | Create a branch | Shell (`git switch -c`) | branch | |
| 2 | Edit code and run tests locally | Shell | passing tests | |
| 3 | Commit with a clear message | Shell | commit | |
| 4 | Push and open the PR | Shell (`gh pr create`) | PR URL | ⚠ |
| 5 | Add screenshots or link the issue if needed | Browser | updated PR | |
| 6 | Draft the team announcement | Chat connector | draft | ⚠ send |

**Done when:** CI on the PR is green (or failures are reported) and the announcement is sent or waiting.
