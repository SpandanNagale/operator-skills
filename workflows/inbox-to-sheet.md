---
name: inbox-to-sheet
description: Pull an attachment or figures from an email, update a spreadsheet, and send a summary.
skills: [operator, connectors-mcp, data-handoff, verification, safety-gates]
---

# Workflow: Inbox → Spreadsheet → Summary

| # | Step | App | Rung | Output | Gate |
|---|---|---|---|---|---|
| 1 | Find the message (sender, subject, date) | Mail | Connector | message ID | |
| 2 | Download the attachment | Mail | Connector | `01_raw.xlsx` / `.pdf` | |
| 3 | Extract and clean rows | Workspace | Code | `02_clean.csv`, totals | |
| 4 | Append to the master sheet | Sheets | Connector / file bridge | updated sheet | |
| 5 | Verify row count and totals | Sheets | Connector | evidence | |
| 6 | Draft the summary with key figures | Mail / chat | Connector | draft | ⚠ send on approval |

**Done when:** the sheet totals match the source and the summary is sent (or waiting for approval).
