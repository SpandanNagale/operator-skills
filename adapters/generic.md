# Any other agent

```bash
operator-skills init --agent generic --dest path/to/skills
```
Each skill is a plain Markdown file with YAML frontmatter (`name`, `description`, `metadata`). Load `operator/SKILL.md` into the system prompt or the agent's rules file. It references the other skills by name.
