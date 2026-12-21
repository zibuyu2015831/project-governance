# Project Governance

Project Governance is a Claude Code plugin for starting a repository with a small, reviewable documentation governance layer. The `new-project` skill guides a user through purpose, problem, users, non-goals, platform, and machine-check choices. Only an explicitly confirmed JSON brief can generate project constraints.

The plugin also provides `governance-check` and `governance-review`, a portable Python generator, a read-only checker, templates for `AGENTS.md`, `dev_docs/`, `plans/`, and `.githooks/`, plus an isolated review agent. Load it during development with `claude --plugin-dir /path/to/project-governance`, or copy `skills/new-project/` to a personal skills directory when only the discovery skill is needed.

The templates are intentionally generic. Product-specific rules, privacy boundaries, issue trackers, and CI integrations belong in the generated project's confirmed adapter layer.
