---
name: tool-routing
description: Use at the start of any task that touches more than one app or surface, to choose the cheapest reliable tool for each step (connector, shell, files, browser or desktop control).
metadata:
  version: 0.1.0
  category: core
  tags: [routing, planning, multi-app]
  risk: low
  status: beta
  related-skills: [task-planning, connectors-mcp, shell-automation, browser-automation, desktop-control]
---

# Tool Routing

## Purpose
Pick the right tool for **each step** of a cross-app task. Desktop control (screenshots and clicks) is slow and fragile, while connectors and CLIs are fast and repeatable. Most failed or slow agent runs used a tool several rungs too high on the ladder.

## When to Use
- A task touches two or more apps, websites or surfaces.
- You are about to start clicking through a UI and haven't checked for a faster route.
- A step keeps failing and you need a fallback.

## When Not to Use
- A single, obvious tool call answers the request (one search, one file read).

## Inputs
- The task plan (see `task-planning`), or at least the list of steps.
- The tools actually available this session (connectors, CLIs, browsers, granted folders and apps).

## Workflow
1. For each step, walk down the ladder and stop at the first rung that can do it:
   1. **Connector / MCP tool** for that app: structured data, auth handled.
   2. **CLI / shell** on the device (`git`, `gh`, `ffmpeg`, `pandoc`, Python): scriptable and verifiable.
   3. **File bridge**: read or write the file directly instead of opening it in its app.
   4. **Browser**: the one already signed in first, then a cloud or headless browser.
   5. **Desktop control**: only for native apps with no API or CLI.
2. Check that the chosen tool really exists (`which <cli>`, list connectors, list browsers) before committing to it.
3. If a connector exists but isn't connected, suggest connecting it once. Meanwhile continue on the next rung.
4. Write the chosen rung next to each step in the plan.

| Situation | Rung |
|---|---|
| Read or send mail, calendar, docs, chat, tickets | Connector |
| Bulk renames, format conversion, batch edits | Shell script |
| Version control and code hosting | `git` + host CLI → connector → browser |
| Public page, read-only | Web fetch / search |
| Page behind the user's login, forms, dashboards | Signed-in browser |
| Design tools, legacy apps, OS dialogs | Desktop control |
| A website that is open in a desktop browser window | Browser tool, **not** desktop control |

## Safety Constraints
- Routing never skips approval gates: the same `safety-gates` apply whichever rung you use.
- Don't pick a rung just to get around a block (for example, scripting a site that refused the browser).

## Validation
- Every step in the plan has a rung, and the tool for that rung is confirmed available.
- No step uses desktop control where a connector, CLI or browser could do the job.

## Failure Modes
- **Click-storm**: more than ~10 UI actions for something a CLI does in one command. Drop to the CLI.
- **Scraping structured data**: parsing HTML that a connector returns as JSON. Use the connector.
- **Paging through results**: dozens of calls to read a large list. Export to a file and process in code.

## Related Skills
`task-planning`, `connectors-mcp`, `shell-automation`, `device-files`, `browser-automation`, `desktop-control`, `failure-recovery`
