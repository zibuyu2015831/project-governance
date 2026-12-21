#!/usr/bin/env python3
"""Generate a minimal, portable governance layer from a confirmed JSON brief."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_governance import parse_caps  # noqa: E402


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
    "caps",
)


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


def build_context(brief: dict) -> dict[str, str]:
    context: dict[str, str] = {}
    unresolved: list[str] = []
    for key, label in TEXT_LABELS.items():
        if not isinstance(brief[key], str):
            raise ValueError(f"{key} must be a string")
        value = brief[key].strip()
        if value.lower() in {"", "unknown"}:
            unresolved.append(label)
            value = "待确认"
        context[key] = value
    for key in LIST_FIELDS:
        context[key] = list_text(brief[key])
    context["unresolved"] = list_text(unresolved) if unresolved else "- （无）"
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


def hook_text() -> str:
    return (
        "#!/bin/sh\n"
        "set -eu\n"
        "hook_dir=$(CDPATH= cd -- \"$(dirname \"$0\")\" && pwd)\n"
        "root=$(cd \"$hook_dir/..\" && pwd)\n"
        "python3 \"$root/scripts/check_governance.py\" \"$root\"\n"
    )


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
    except (OSError, json.JSONDecodeError) as exc:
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
    target.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    template_root = root / "templates" / "project"
    created: list[str] = []
    skipped: list[str] = []

    for source in sorted(template_root.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(template_root)
        destination = target / relative
        write_if_missing(destination, render(source.read_text(encoding="utf-8"), context), created, skipped)

    config = {"version": 1, "caps": brief["caps"], "repository_host": brief["repository_host"]}
    write_if_missing(target / ".governance.json", json.dumps(config, ensure_ascii=False, indent=2) + "\n", created, skipped)
    write_if_missing(target / "scripts" / "check_governance.py", (root / "scripts" / "check_governance.py").read_text(encoding="utf-8"), created, skipped)
    hook = target / ".githooks" / "pre-push"
    if write_if_missing(hook, hook_text(), created, skipped):
        hook.chmod(0o755)
    write_if_missing(target / ".gitignore", ".scratch/\n", created, skipped)

    print("created:")
    for path in created:
        print(f"  {path}")
    if skipped:
        print("skipped (already exists):")
        for path in skipped:
            print(f"  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
