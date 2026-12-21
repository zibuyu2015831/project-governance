#!/usr/bin/env python3
"""Generate a minimal, portable governance layer from a confirmed JSON brief."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED = (
    "project_name",
    "purpose",
    "problem",
    "users",
    "first_outcome",
    "non_goals",
    "platform",
    "language",
    "repository_host",
    "existing_code",
    "machine_checks",
    "human_decisions",
    "caps",
)


def list_text(value: object) -> str:
    if not isinstance(value, list):
        raise ValueError("list fields must be JSON arrays")
    return "\n".join(f"- {item}" for item in value) or "- （暂无）"


def build_context(brief: dict) -> dict[str, str]:
    return {
        "project_name": str(brief["project_name"]),
        "purpose": str(brief["purpose"]),
        "problem": str(brief["problem"]),
        "users": list_text(brief["users"]),
        "first_outcome": str(brief["first_outcome"]),
        "non_goals": list_text(brief["non_goals"]),
        "platform": str(brief["platform"]),
        "language": str(brief["language"]),
    }


def render(text: str, context: dict[str, str]) -> str:
    for key, value in context.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def write_if_missing(path: Path, content: str, created: list[str], skipped: list[str]) -> None:
    if path.exists():
        skipped.append(str(path))
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    created.append(str(path))


def hook_text() -> tuple[str, str]:
    limits = (
        "#!/bin/sh\n"
        "set -eu\n"
        "hook_dir=$(CDPATH= cd -- \"$(dirname \"$0\")\" && pwd)\n"
        "root=$(cd \"$hook_dir/..\" && pwd)\n"
        "python3 \"$root/scripts/check_governance.py\" \"$root\"\n"
    )
    pre_push = (
        "#!/bin/sh\n"
        "set -eu\n"
        "hook_dir=$(CDPATH= cd -- \"$(dirname \"$0\")\" && pwd)\n"
        "root=$(cd \"$hook_dir/..\" && pwd)\n"
        "python3 \"$root/scripts/check_governance.py\" \"$root\"\n"
    )
    return limits, pre_push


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
    missing = [key for key in REQUIRED if key not in brief]
    if missing:
        raise SystemExit("brief is missing: " + ", ".join(missing))
    if not isinstance(brief["caps"], dict):
        raise SystemExit("brief.caps must be an object")
    context = build_context(brief)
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
    limits, pre_push = hook_text()
    write_if_missing(target / ".githooks" / "doc-limits.sh", limits, created, skipped)
    write_if_missing(target / ".githooks" / "pre-push", pre_push, created, skipped)
    write_if_missing(target / ".gitignore", ".scratch/\n", created, skipped)
    for hook in (target / ".githooks" / "doc-limits.sh", target / ".githooks" / "pre-push"):
        if hook.exists():
            hook.chmod(0o755)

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
