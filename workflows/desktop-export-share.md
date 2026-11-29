---
name: desktop-export-share
description: Export a file from a native desktop app, upload it to cloud storage and return a share link.
skills: [operator, desktop-control, device-files, connectors-mcp, safety-gates]
---

# Workflow: Desktop Export → Cloud → Share Link

| # | Step | Rung | Output | Gate |
|---|---|---|---|---|
| 1 | Open the app and export via menu or shortcut to a known folder | Desktop control | file on disk | |
| 2 | Confirm the file exists with the expected size and type | File bridge | evidence | |
| 3 | Upload to cloud storage | Drive/Dropbox connector | file ID | |
| 4 | Set sharing | Connector | share link | ⚠ who can access |

**Done when:** the link opens the right file with the agreed permissions.
