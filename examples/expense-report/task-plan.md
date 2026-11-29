# Task Plan

**Goal:** Log this month's receipts and report the total to the manager.
**Final output:** 3 new rows in "Expenses 2026" + an email to the manager.  **Destination:** Sheets, Mail
**Assumptions:** "This month" = 1–30 Nov; currency INR.

| # | Step | Input | Output | App | Rung | Gate | Depends on |
|---|---|---|---|---|---|---|---|
| 1 | Search mail for receipts | query `has:attachment receipt after:2026/11/01` | 3 message IDs | Mail | connector | — | |
| 2 | Download PDFs | IDs | `01_r1.pdf`…`01_r3.pdf` | Mail | connector | — | 1 |
| 3 | Extract vendor, date, amount | PDFs | `02_rows.csv` | Workspace | code | — | 2 |
| 4 | Append rows | CSV | sheet rows 41–43 | Sheets | connector | — | 3 |
| 5 | Draft email with total | totals | draft | Mail | connector | ⚠ send | 4 |
| 6 | Verify sheet + sent mail | | evidence | | connector | — | 5 |
