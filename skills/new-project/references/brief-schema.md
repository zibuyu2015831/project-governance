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
  "platform": "platform or unknown",
  "language": "language or unknown",
  "repository_host": "github | gitlab | local | unknown",
  "existing_code": "none | existing repository | unknown",
  "machine_checks": ["documentation limits", "active plan count"],
  "human_decisions": ["product scope"],
  "caps": {
    "product_lines": 850,
    "engineering_lines": 1100,
    "file_lines": 400,
    "constraint_files": 12,
    "active_plans": 3
  }
}
```

Unknown values must remain `unknown` or an empty list. The generator validates required keys and refuses a missing confirmation flag.
