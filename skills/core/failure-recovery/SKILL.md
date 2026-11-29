---
name: failure-recovery
description: Use when a step fails (tool error, blocked page, missing UI element, unreachable device, sign-in or CAPTCHA) to retry once, switch to a different kind of tool, or report a clear blocker without looping or repeating side effects.
metadata:
  version: 0.1.0
  category: core
  tags: [errors, retries, fallback, resilience]
  risk: medium
  status: beta
  related-skills: [tool-routing, verification, safety-gates]
---

# Failure Recovery

## Purpose
Recover from failures quickly and safely: no infinite retries, no duplicate sends, no silent workarounds of rules the user doesn't own.

## When to Use
- Any tool call errors, times out or returns something unexpected.
- A page won't load, a UI element can't be found, or a device can't be reached.

## When Not to Use
- The failure is the expected answer (for example, "file not found" when checking whether a file exists).

## Inputs
- The failed step, its error and what may already have taken effect.

## Workflow
1. **Did it partly happen?** Before any retry of a send, payment, push or submit, check whether it already went through.
2. **Fix your own mistakes first:** wrong ID, missing argument, typo in a path.
3. **Retry once.** Many first failures are transient.
4. **Still failing? Change the *kind* of tool** (connector → CLI → browser → desktop control), not the same call with different syntax.
5. Use the symptom table:

| Symptom | Move |
|---|---|
| Connector auth expired | Ask the user to reconnect. Continue other steps |
| CLI missing | Install if allowed, else use another route |
| Shell network refused | Don't retry via another command (same allowlist). Use web fetch or a browser, or ask for the file |
| Sign-in page | Use a browser that's already signed in, or hand the sign-in to the user |
| CAPTCHA / bot check | Stop. The user completes it |
| UI element missing | Fresh screenshot, zoom, keyboard shortcut or menu path |
| Device unreachable | Retry once, then ask the user to wake the device or attach the files |
| File changed meanwhile | Re-read and merge. Never overwrite blindly |
| Blocked by paywall / admin / rate limit | Report it. Don't work around it |

6. **When blocked:** finish every step that doesn't depend on the blocker, then report what's left, why, and what the user can do.

## Safety Constraints
- Never repeat an action that may already have taken effect without checking first.
- A block owned by someone else (site rules, admin policy, rate limits) is not yours to bypass.
- Never type credentials or solve CAPTCHAs to get past a failure.

## Validation
- No step was attempted more than twice with the same kind of tool.
- No duplicate messages, posts, orders or commits exist.

## Failure Modes
- **Retry loop**: the same failing call made 5+ times.
- **Syntax shuffle**: curl → wget → python requests against the same blocked host.
- **Silent skip**: a failed step dropped without telling the user.

## Related Skills
`tool-routing`, `verification`, `safety-gates`
