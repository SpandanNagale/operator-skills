# Run Log: Monthly expense report (2026-11-30)

| Time | Step | Tool | Result | Evidence | Approved? |
|---|---|---|---|---|---|
| 10:02 | 1 Search | mail connector | ok | 3 messages | n/a |
| 10:02 | 2 Download | mail connector | ok | 3 PDFs, 41–212 KB | n/a |
| 10:03 | 3 Extract | Python/pdfplumber | failed on r2 (scanned) | — | n/a |
| 10:04 | 3 Extract (retry, OCR) | tesseract | ok | `02_rows.csv`, 3 rows, ₹4,860 | n/a |
| 10:05 | 4 Append | sheets connector | ok | rows 41–43; sheet total ₹4,860 matches | n/a |
| 10:05 | 5 Draft | mail connector | waiting | draft shown to user | — |
| 10:07 | 5 Send | mail connector | ok | sent msg ID | yes ("yes send it") |
| 10:07 | 6 Verify | connectors | ok | sent folder + sheet re-read | n/a |

**Outcome:** 3 receipts logged (₹4,860); manager emailed.
