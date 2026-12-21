---
name: governance-check
description: Check a repository's documentation governance layer, active plan count, and generated project structure.
---

Run the repository-local checker:

```bash
python3 <plugin-root>/scripts/check_governance.py <target>
```

Treat any non-zero result as unfinished. Report the exact failed rule and path, then suggest the smallest repair. Do not silently delete or rewrite files to make the check pass.
