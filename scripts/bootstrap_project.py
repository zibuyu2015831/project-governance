#!/usr/bin/env python3
"""Generate a minimal, portable governance layer from a confirmed JSON brief."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_governance import COMMIT_FORMATS, parse_caps  # noqa: E402


REQUIRED = (
    "project_name",
    "purpose",
    "problem",
    "users",
    "first_outcome",
    "non_goals",
    "future_constraints",
    "platform",
    "language",
    "repository_host",
    "machine_checks",
    "human_decisions",
    "commit_format",
    "caps",
)
COMMIT_SECTION = """
## 提交信息

提交信息必须包含非空的 `WHAT:`、`WHY:`、`VERIFY:` 行，由 `.githooks/commit-msg` 检查；合并、撤销或 cherry-pick 过程中的提交，以及 `fixup!`、`squash!` 提交豁免（它们的提交信息由 git 生成或沿用原提交）。本地 hook 拦不住托管平台网页合并时生成的提交信息，需要强制时在 CI 中复核。
"""


# Existing files the generator skips but the governance layer depends on.
WIRING_NOTES = {
    "CLAUDE.md": "CLAUDE.md: add a line `@AGENTS.md` (Claude Code reads only CLAUDE.md)",
    "AGENTS.md": "AGENTS.md: add the working rules from the template and a link to dev_docs/README.md",
    ".githooks/pre-push": ".githooks/pre-push: add a line `python3 scripts/check_governance.py .`",
    ".githooks/commit-msg": ".githooks/commit-msg: add the WHAT:/WHY:/VERIFY: check (the governance checker cannot verify it)",
}


def list_text(value: object) -> str:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError("list fields must be JSON arrays of strings")
    return "\n".join(f"- {item}" for item in value) or "- （暂无）"


TEXT_LABELS = {
    "project_name": "项目名称",
    "purpose": "目的",
    "problem": "问题",
    "first_outcome": "第一项有用结果",
    "platform": "平台",
    "language": "语言",
    "repository_host": "代码托管",
}
LIST_FIELDS = ("users", "non_goals", "future_constraints", "machine_checks", "human_decisions")
# Template files generated only when the brief holds confirmed content for them.
ON_DEMAND = {Path("dev_docs/product/future-constraints.md"): "future_constraints"}


LINE_BREAKS = re.compile("[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")  # every separator str.splitlines() honours


def single_line(key: str, value: str) -> str:
    if LINE_BREAKS.search(value):
        raise ValueError(f"{key} must be a single line")
    return value


def build_context(brief: dict) -> dict[str, str]:
    context: dict[str, str] = {}
    unresolved: list[str] = []
    for key, label in TEXT_LABELS.items():
        if not isinstance(brief[key], str):
            raise ValueError(f"{key} must be a string")
        value = single_line(key, brief[key].strip())
        if value.lower() in {"", "unknown"}:
            unresolved.append(label)
            value = "待确认"
        context[key] = value
    for key in LIST_FIELDS:
        context[key] = list_text(brief[key])
        for item in brief[key]:
            if not item.strip():
                raise ValueError(f"{key} items must not be blank")
            single_line(key, item)
    # Every project has users, so an empty list can only mean unknown.
    if not brief["users"]:
        unresolved.append("用户")
        context["users"] = "待确认"
    context["unresolved"] = list_text(unresolved) if unresolved else "- （无）"
    if brief["commit_format"] not in COMMIT_FORMATS:
        raise ValueError("commit_format must be one of: " + ", ".join(COMMIT_FORMATS))
    context["commit_section"] = COMMIT_SECTION if brief["commit_format"] == "structured" else ""
    return context


def render(text: str, context: dict[str, str]) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda match: context.get(match.group(1), match.group(0)), text)


def write_if_missing(path: Path, content: str, created: list[str], skipped: list[str]) -> bool:
    if path.exists():
        skipped.append(str(path))
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    created.append(str(path))
    return True


def nearest_existing(path: Path) -> Path:
    while not (path.is_symlink() or path.exists()):
        path = path.parent
    return path


def hook_text() -> str:
    return (
        "#!/bin/sh\n"
        "set -eu\n"
        "hook_dir=$(CDPATH= cd -- \"$(dirname \"$0\")\" && pwd)\n"
        "root=$(cd \"$hook_dir/..\" && pwd)\n"
        "python3 \"$root/scripts/check_governance.py\" \"$root\"\n"
    )


def commit_hook_text() -> str:
    return (
        "#!/bin/sh\n"
        "# Require structured commit fields; see dev_docs/README.md.\n"
        "set -eu\n"
        "message=$1\n"
        "git_dir=$(git rev-parse --git-dir 2>/dev/null || echo .git)\n"
        "if [ -f \"$git_dir/MERGE_HEAD\" ] || [ -f \"$git_dir/REVERT_HEAD\" ] || [ -f \"$git_dir/CHERRY_PICK_HEAD\" ]; then\n"
        "  exit 0\n"
        "fi\n"
        "case $(head -n 1 \"$message\") in\n"
        "  \"fixup! \"*|\"squash! \"*) exit 0 ;;\n"
        "esac\n"
        "# git discards everything below the scissors line written by `git commit -v`.\n"
        "body=$(sed '/^# -\\{24\\} >8 -\\{24\\}$/,$d' \"$message\")\n"
        "missing=\n"
        "for field in WHAT WHY VERIFY; do\n"
        "  printf '%s\\n' \"$body\" | grep -q \"^$field:[[:space:]]*[^[:space:]]\" || missing=\"$missing $field\"\n"
        "done\n"
        "if [ -n \"$missing\" ]; then\n"
        "  echo \"commit message is missing non-empty field(s):$missing (see dev_docs/README.md)\" >&2\n"
        "  exit 1\n"
        "fi\n"
    )


def preflight(target: Path, outputs: list[tuple[Path, str, bool]]) -> None:
    # Check every directory the outputs need before writing, so a blocked path cannot leave a partial result.
    needed = {target, *(parent for path, _, _ in outputs for parent in path.parents if target in parent.parents)}
    blocked = sorted(str(path) for path in needed if (path.is_symlink() or path.exists()) and not path.is_dir())
    if blocked:
        raise SystemExit("cannot generate: not a directory: " + ", ".join(blocked))
    occupied = [str(path) for path, _, _ in outputs if (path.is_symlink() or path.exists()) and not path.is_file()]
    if occupied:
        raise SystemExit("cannot generate: not a regular file: " + ", ".join(occupied))
    # A symlinked directory would carry generated files outside the target.
    linked = sorted(str(path) for path in needed if path != target and path.is_symlink())
    if linked:
        raise SystemExit("cannot generate: symlinked directory: " + ", ".join(linked))
    anchors = {nearest_existing(path.parent) for path, _, _ in outputs if not (path.is_symlink() or path.exists())}
    blocked = sorted(str(path) for path in anchors if not path.is_dir())
    if blocked:
        raise SystemExit("cannot generate: not a directory: " + ", ".join(blocked))
    unwritable = sorted(str(path) for path in anchors if not os.access(path, os.W_OK | os.X_OK))
    if unwritable:
        raise SystemExit("cannot generate: not writable: " + ", ".join(unwritable))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("--brief", type=Path, required=True)
    parser.add_argument("--confirmed", action="store_true")
    args = parser.parse_args()

    if not args.confirmed:
        raise SystemExit("refusing to generate constraints without --confirmed")
    try:
        brief = json.loads(args.brief.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"cannot read brief: {exc}") from exc
    if not isinstance(brief, dict):
        raise SystemExit("invalid brief: must be a JSON object")
    missing = [key for key in REQUIRED if key not in brief]
    if missing:
        raise SystemExit("brief is missing: " + ", ".join(missing))
    try:
        parse_caps(brief["caps"])
        context = build_context(brief)
    except (ValueError, TypeError) as exc:
        raise SystemExit(f"invalid brief: {exc}") from exc
    target = args.target.resolve()
    root = Path(__file__).resolve().parents[1]
    template_root = root / "templates" / "project"
    outputs: list[tuple[Path, str, bool]] = []
    for source in sorted(template_root.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(template_root)
        if relative in ON_DEMAND and not brief[ON_DEMAND[relative]]:
            continue
        outputs.append((target / relative, render(source.read_text(encoding="utf-8"), context), False))
    config = {"version": 1, "caps": parse_caps(brief["caps"]), "commit_format": brief["commit_format"]}
    outputs.append((target / ".governance.json", json.dumps(config, ensure_ascii=False, indent=2) + "\n", False))
    outputs.append((target / "scripts" / "check_governance.py", (root / "scripts" / "check_governance.py").read_text(encoding="utf-8"), False))
    outputs.append((target / ".githooks" / "pre-push", hook_text(), True))
    if brief["commit_format"] == "structured":
        outputs.append((target / ".githooks" / "commit-msg", commit_hook_text(), True))
    outputs.append((target / ".scratch" / ".gitignore", "*\n!.gitignore\n", False))

    try:
        preflight(target, outputs)
    except OSError as exc:  # e.g. a directory that cannot be searched; Python 3.9 raises here
        raise SystemExit(f"cannot generate: {exc}") from exc

    target.mkdir(parents=True, exist_ok=True)
    created: list[str] = []
    skipped: list[str] = []
    for path, content, executable in outputs:
        if write_if_missing(path, content, created, skipped) and executable:
            path.chmod(0o755)

    print("created:")
    for path in created:
        print(f"  {path}")
    if skipped:
        print("skipped (already exists):")
        for path in skipped:
            print(f"  {path}")
    claude, agents = target / "CLAUDE.md", target / "AGENTS.md"
    claude_is_agents = claude.is_file() and agents.is_file() and os.path.samefile(claude, agents)
    notes = [
        note for relative, note in WIRING_NOTES.items()
        if str(target / relative) in skipped and not (relative == "CLAUDE.md" and claude_is_agents)
    ]
    if notes:
        print("wire these existing files in by hand (the governance layer is inert until you do):")
        for note in notes:
            print(f"  - {note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
