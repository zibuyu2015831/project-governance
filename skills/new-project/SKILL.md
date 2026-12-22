---
name: new-project
description: Guide a user through project discovery and, after explicit confirmation, generate a portable documentation governance layer for a new repository.
---

# New project governance

Use this skill when the user is starting a repository and wants its product intent, constraints, decisions, plans, and documentation workflow made explicit.

## Discovery

Ask one focused question at a time. Resolve, in order:

1. project name and one-sentence purpose;
2. problem, target users, and the first useful outcome;
3. explicit non-goals and boundaries;
4. known future goals that already constrain the current design (for example multiple providers, offline use, or API compatibility), recorded as constraints rather than a roadmap;
5. platform, language, repository host, and whether code already exists (existing code shapes what to read first; it is not a brief field);
6. which rules must be machine-checked and which remain human decisions;
7. document caps and the optional structured-commit module (`commit_format`: `none` or `structured`); it is an external workflow, so ask instead of defaulting, and explain that `structured` adds a `commit-msg` hook requiring `WHAT:`, `WHY:` and `VERIFY:` lines.

Record answers in a draft JSON brief under the target project's `.scratch/governance/brief.json`. Before writing it, create `.scratch/.gitignore` containing `*` and `!.gitignore` (that file is committed, so every clone ignores the rest of `.scratch/`), so drafts and local research are never committed, even when the repository already has its own `.gitignore`. Every value must be a single line. Mark unknowns explicitly; do not convert an inference into a rule.

## Confirmation gate

Before generating any `AGENTS.md` or `dev_docs/` constraint, show the brief and the unresolved decisions. Ask the user to confirm the brief as the source for generation. A draft or a conversational “sounds good” without a clear confirmation is not enough.

## Generation

After confirmation, run:

```bash
python3 <plugin-root>/scripts/bootstrap_project.py <target> --brief <target>/.scratch/governance/brief.json --confirmed
```

The generator is intentionally conservative: it creates missing files, never overwrites existing files, and does not create GitHub resources or change git configuration. It writes nothing when a file blocks a needed directory, a non-regular file blocks a needed file, an output path passes through a symlinked directory inside the target, or a new file is needed in a directory it cannot write or search. On day one it creates only the baseline documents; `future-constraints.md` appears only when the brief lists future constraints, and the other on-demand documents are listed in the routing table of `dev_docs/README.md` and created when their first confirmed entry exists. Report every created path and any skipped path.

## Existing repositories

The generator skips files that already exist. When it skips `CLAUDE.md`, `AGENTS.md`, `.githooks/pre-push` or `.githooks/commit-msg`, it prints how to wire each one in; until that is done the governance layer is inert, and the checker fails on the first three. Show the user the exact text to add and let them confirm the edit; never overwrite their file. If the repository already uses another hook manager or `.git/hooks/`, run the checker from it instead of setting `core.hooksPath`: setting it makes git ignore those hooks, and leaving it unset means git never runs `.githooks/`. Checker failures caused by existing structure (for example `plans/done/` or an oversized `dev_docs/`) are for the user to resolve: propose which content to distil into the routed documents and which to delete, and do not delete anything without confirmation.

## Follow-up

Run the governance check after generation. In a git repository, tell the user to run `git config core.hooksPath .githooks` once; until then git runs none of the generated hooks. For a new feature, create a plan in `plans/` and delete it as part of closure. Use `governance-review` before implementation when the change affects a durable rule, privacy, deletion semantics, or an external workflow.

Read `references/brief-schema.md` before writing the JSON brief.
