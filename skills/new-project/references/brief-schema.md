# Brief schema

The discovery skill writes a JSON object with these fields:

```json
{
  "project_name": "Example",
  "purpose": "One sentence describing the project",
  "problem": "The problem it addresses",
  "users": ["primary user"],
  "first_outcome": "The first useful outcome",
  "non_goals": ["explicitly out of scope"],
  "future_constraints": ["future goal: what it requires of the current design"],
  "platform": "platform or unknown",
  "language": "language or unknown",
  "repository_host": "github | gitlab | local | unknown",
  "machine_checks": ["npm test"],
  "human_decisions": ["product scope"],
  "commit_format": "none | structured",
  "caps": {
    "product_lines": 850,
    "engineering_lines": 1100,
    "file_lines": 400,
    "constraint_files": 12,
    "active_plans": 3,
    "entry_lines": 150
  }
}
```

Unknown text values must remain `unknown` and unknown lists empty; the generator renders unknown text fields and an empty `users` list as “待确认” and lists them under the brief's unresolved section instead of presenting them as confirmed. Other empty lists render as “（暂无）”: nothing confirmed yet. `commit_format` and `caps` have no unknown value: ask until the user chooses. `machine_checks` lists project-specific commands; the governance checker itself is already wired in. `future_constraints` records only future goals that already constrain the current design, not a roadmap. `commit_format` is `structured` only when the user opted into structured commit messages; it adds a `commit-msg` hook and a section in `dev_docs/README.md`. `entry_lines` caps the combined length of `AGENTS.md` and `CLAUDE.md`, the default context. Text fields must be single-line strings, list fields arrays of non-blank single-line strings, and every cap a positive integer. The generator validates all of this before writing anything, and refuses a missing confirmation flag.
