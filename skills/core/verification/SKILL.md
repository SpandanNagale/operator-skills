---
name: verification
description: Use after each meaningful step and before reporting completion, to confirm outputs are correct, complete and in the right place by checking them against their sources.
metadata:
  version: 0.1.0
  category: core
  tags: [verification, qa, checks]
  risk: low
  status: beta
  related-skills: [data-handoff, failure-recovery, task-planning]
---

# Verification

## Purpose
"Done" means checked, not just attempted. Agents often report success after an action that silently failed: a form that didn't submit, a paste that got truncated, a file saved to the wrong folder.

## When to Use
- After any step that writes, sends, uploads or transforms something.
- Before telling the user the task is complete.

## When Not to Use
- Pure read-only lookups where the answer is the output.

## Inputs
- The step's expected output and destination from the plan.
- The source data the output was derived from.

## Workflow
1. **Re-observe, don't assume.** Reopen the file, reload the page, re-query the record, take a fresh screenshot.
2. **Check content against the source:**
   - Numbers: re-run the arithmetic in code.
   - Data: row counts, totals, sample rows.
   - Text: facts against cited sources; the end of the text is present.
   - Media: it renders, with the right dimensions or length.
3. **Check location and format:** the right folder, channel, account and file type.
4. **Check side effects:** nothing extra was sent, created or changed.
5. For high-stakes work, have a separate pass check the output without seeing how it was made.
6. Record results in the run log (`templates/run-log.md`).

## Safety Constraints
- Verification is read-only. Don't "test" by re-sending, re-submitting or re-posting.

## Validation
- Every write step in the plan has a matching verification entry with evidence: a path, URL, count or screenshot.

## Failure Modes
- **Trusting the success toast**: UI says "Saved" but the request failed.
- **Checking the start only**: long content truncated at the end.
- **Verifying against your own output** instead of the original source.

## Related Skills
`data-handoff`, `failure-recovery`, `task-planning`
