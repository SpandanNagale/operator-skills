---
name: meeting-prep
description: Build a one-page briefing for an upcoming meeting from the calendar, docs and recent threads.
skills: [operator, connectors-mcp, data-handoff]
---

# Workflow: Meeting Prep

| # | Step | Rung | Output | Gate |
|---|---|---|---|---|
| 1 | Get the next meeting, attendees and agenda | Calendar connector | event | |
| 2 | Find linked docs and recent threads with attendees | Drive/Mail/Chat connectors | sources | |
| 3 | Write the briefing: context, open questions, decisions needed | Docs | briefing | |
| 4 | Deliver to the user, or send to attendees | Docs / mail | link | ⚠ if sending |
