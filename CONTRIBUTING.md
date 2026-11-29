# Contributing

Thanks for helping make agents better operators.

## Adding or changing a skill
1. Create `skills/<category>/<skill-name>/SKILL.md` (copy an existing one).
2. Frontmatter: `name` (kebab-case, equals the folder name), `description` (40–1024 chars, says *when* to use it, no angle brackets) and `metadata` with `version`, `category`, `tags`, `risk` (low/medium/high), `status` (experimental/alpha/beta/stable), `related-skills`.
3. Body sections, all required: Purpose, When to Use, When Not to Use, Inputs, Workflow, Safety Constraints, Validation, Failure Modes, Related Skills.
4. High-risk skills must reference `safety-gates`.
5. Run `operator-skills validate --strict` and `pytest`.

## Adding a workflow
Use `templates/recipe.md`. Every skill listed in `skills:` must exist. Mark outward or irreversible steps with ⚠.

## Pull requests
- One topic per PR. Update `CHANGELOG.md`.
- CI must pass: tests on Linux/macOS/Windows × Python 3.10–3.13, ruff, strict validation.

## Ground rules
Skills must never instruct agents to handle credentials, solve CAPTCHAs, bypass access controls or send unapproved messages. PRs that weaken safety will be declined.
