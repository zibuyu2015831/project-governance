#!/usr/bin/env python3
"""Check the generated governance contract without changing the repository."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


REQUIRED = (
    "AGENTS.md",
    "CLAUDE.md",
    "dev_docs/README.md",
    "dev_docs/code-map.md",
    "dev_docs/decisions.md",
    "dev_docs/pitfalls.md",
    "dev_docs/product/brief.md",
    "dev_docs/product/future-constraints.md",
    "dev_docs/product/non-goals.md",
    "dev_docs/product/vision.md",
    ".governance.json",
)
CAP_KEYS = ("product_lines", "engineering_lines", "file_lines", "constraint_files", "active_plans", "entry_lines")
ENTRY_FILES = ("AGENTS.md", "CLAUDE.md")


def line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


def parse_caps(caps: object) -> dict[str, int]:
    if not isinstance(caps, dict):
        raise ValueError("caps must be an object")
    missing = [key for key in CAP_KEYS if key not in caps]
    if missing:
        raise ValueError("caps is missing: " + ", ".join(missing))
    for key in CAP_KEYS:
        value = caps[key]
        if type(value) is not int or value < 1:
            raise ValueError(f"caps.{key} must be a positive integer")
    return {key: caps[key] for key in CAP_KEYS}


def check(root: Path) -> list[str]:
    problems: list[str] = []
    for relative in REQUIRED:
        if not (root / relative).is_file():
            problems.append(f"missing required file: {relative}")

    config_path = root / ".governance.json"
    if not config_path.is_file():
        return problems
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
        caps = parse_caps(config["caps"])
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        problems.append(f"invalid .governance.json: {exc}")
        return problems

    entry_lines = sum(line_count(root / name) for name in ENTRY_FILES if (root / name).is_file())
    if entry_lines > caps["entry_lines"]:
        problems.append(f"default context entry {entry_lines} lines exceeds {caps['entry_lines']}")

    dev_docs = root / "dev_docs"
    constraint_files = [p for p in dev_docs.rglob("*") if p.is_file() and p.relative_to(dev_docs).parts[0] != "reference"]
    if len(constraint_files) > caps["constraint_files"]:
        problems.append(f"constraint file count {len(constraint_files)} exceeds {caps['constraint_files']}")
    product_files = [p for p in constraint_files if p.relative_to(dev_docs).parts[0] == "product"]
    product_lines = sum(line_count(p) for p in product_files)
    engineering_lines = sum(line_count(p) for p in constraint_files if p not in product_files)
    if product_lines > caps["product_lines"]:
        problems.append(f"product docs {product_lines} lines exceeds {caps['product_lines']}")
    if engineering_lines > caps["engineering_lines"]:
        problems.append(f"engineering docs {engineering_lines} lines exceeds {caps['engineering_lines']}")
    for path in constraint_files:
        if line_count(path) > caps["file_lines"]:
            problems.append(f"file {path.relative_to(root)} exceeds {caps['file_lines']} lines")

    plans = root / "plans"
    active_plans = [p for p in plans.rglob("*.md") if p.name.lower() not in {"readme.md", "template.md"}]
    if len(active_plans) > caps["active_plans"]:
        problems.append(f"active plan count {len(active_plans)} exceeds {caps['active_plans']}")
    for forbidden in (plans / "done", plans / "archive", plans / "history"):
        if forbidden.exists():
            problems.append(f"forbidden archive directory exists: {forbidden.relative_to(root)}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", type=Path, default=Path.cwd())
    args = parser.parse_args()
    problems = check(args.root.resolve())
    if problems:
        for problem in problems:
            print(f"FAIL: {problem}", file=sys.stderr)
        return 1
    print(f"OK: governance checks passed for {args.root.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
