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
    "dev_docs/product/non-goals.md",
    "dev_docs/product/vision.md",
    ".governance.json",
)


def line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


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
        caps = config["caps"]
        product_max = int(caps["product_lines"])
        engineering_max = int(caps["engineering_lines"])
        file_max = int(caps["file_lines"])
        file_count_max = int(caps["constraint_files"])
        plan_max = int(caps["active_plans"])
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        problems.append(f"invalid .governance.json: {exc}")
        return problems

    dev_docs = root / "dev_docs"
    constraint_files = [p for p in dev_docs.rglob("*") if p.is_file() and "reference" not in p.parts]
    if len(constraint_files) > file_count_max:
        problems.append(f"constraint file count {len(constraint_files)} exceeds {file_count_max}")
    product_lines = sum(line_count(p) for p in constraint_files if "product" in p.parts)
    engineering_lines = sum(line_count(p) for p in constraint_files if "product" not in p.parts)
    if product_lines > product_max:
        problems.append(f"product docs {product_lines} lines exceeds {product_max}")
    if engineering_lines > engineering_max:
        problems.append(f"engineering docs {engineering_lines} lines exceeds {engineering_max}")
    for path in constraint_files:
        if line_count(path) > file_max:
            problems.append(f"file {path.relative_to(root)} exceeds {file_max} lines")

    plans = root / "plans"
    active_plans = [p for p in plans.glob("*.md") if p.name.lower() not in {"readme.md", "template.md"}]
    if len(active_plans) > plan_max:
        problems.append(f"active plan count {len(active_plans)} exceeds {plan_max}")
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
