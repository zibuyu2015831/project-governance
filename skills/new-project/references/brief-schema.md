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
  "machine_checks": ["documentation limits", "active plan count"],
  "human_decisions": ["product scope"],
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

Unknown values must remain `unknown` or an empty list; the generator renders unknown text fields as “待确认” and lists them under the brief's unresolved section instead of presenting them as confirmed. `future_constraints` records only future goals that already constrain the current design, not a roadmap. `entry_lines` caps the combined length of `AGENTS.md` and `CLAUDE.md`, the default context. Text fields must be strings, list fields arrays of strings, and every cap a positive integer. The generator validates all of this before writing anything, and refuses a missing confirmation flag.
