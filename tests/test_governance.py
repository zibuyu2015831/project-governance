import ast
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = ROOT / "scripts" / "bootstrap_project.py"
CHECK = ROOT / "scripts" / "check_governance.py"
CAPS = {"product_lines": 850, "engineering_lines": 1100, "file_lines": 400, "constraint_files": 12, "active_plans": 3, "entry_lines": 150}


def brief(path: Path, **overrides) -> None:
    data = {
        "project_name": "Example",
        "purpose": "PURPOSE-MARK",
        "problem": "PROBLEM-MARK",
        "users": ["USER-MARK"],
        "first_outcome": "OUTCOME-MARK",
        "non_goals": ["NONGOAL-MARK"],
        "future_constraints": ["FUTURE-MARK"],
        "platform": "PLATFORM-MARK",
        "language": "LANGUAGE-MARK",
        "repository_host": "HOST-MARK",
        "machine_checks": ["MACHINE-MARK"],
        "human_decisions": ["HUMAN-MARK"],
        "commit_format": "none",
        "caps": CAPS,
    }
    data.update(overrides)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class GovernanceTests(unittest.TestCase):
    def run_check(self, target: Path) -> subprocess.CompletedProcess:
        return subprocess.run(["python3", str(CHECK), str(target)], text=True, capture_output=True)

    def bootstrap(self, directory: str, name: str = "project", **overrides) -> Path:
        target = Path(directory) / name
        source = Path(directory) / "brief.json"
        brief(source, **overrides)
        subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], check=True, capture_output=True)
        return target

    def generated_markdown(self, target: Path) -> str:
        return "\n".join(p.read_text(encoding="utf-8") for p in sorted(target.rglob("*.md")))

    def test_bootstrap_generates_and_check_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            checked = self.run_check(target)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertTrue((target / "dev_docs/product/brief.md").is_file())
            self.assertTrue((target / ".githooks/pre-push").stat().st_mode & 0o111)
            hook = subprocess.run(["sh", str(target / ".githooks/pre-push")], cwd=ROOT, text=True, capture_output=True)
            self.assertEqual(hook.returncode, 0, hook.stderr)

    def test_generates_only_the_baseline_on_day_one(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            generated = sorted(str(p.relative_to(target)) for p in target.rglob("*") if p.is_file())
            self.assertEqual(generated, sorted([
                ".githooks/pre-push",
                ".governance.json",
                ".scratch/.gitignore",
                "AGENTS.md",
                "CLAUDE.md",
                "dev_docs/README.md",
                "dev_docs/decisions.md",
                "dev_docs/product/brief.md",
                "dev_docs/product/future-constraints.md",
                "dev_docs/product/non-goals.md",
                "plans/.gitkeep",
                "scripts/check_governance.py",
            ]))

    def test_future_constraints_file_only_when_confirmed(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory, future_constraints=[])
            self.assertFalse((target / "dev_docs/product/future-constraints.md").exists())
            self.assertIn("product/future-constraints.md", (target / "dev_docs/README.md").read_text(encoding="utf-8"))
            checked = self.run_check(target)
            self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_generated_links_resolve(self):
        for future in ([], ["FUTURE-MARK"]):
            with self.subTest(future=future), tempfile.TemporaryDirectory() as directory:
                target = self.bootstrap(directory, future_constraints=future)
                for page in target.rglob("*.md"):
                    for link in re.findall(r"\]\(([^)#]+)\)", page.read_text(encoding="utf-8")):
                        self.assertTrue((page.parent / link).exists(), f"{page.relative_to(target)} -> {link}")

    def test_routing_table_covers_on_demand_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            readme = (self.bootstrap(directory) / "dev_docs/README.md").read_text(encoding="utf-8")
            for route in ("product/vision.md", "pitfalls.md", "code-map.md", ".scratch/"):
                self.assertIn(route, readme)

    def test_on_demand_documents_are_capped_when_present(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            (target / "dev_docs/pitfalls.md").write_text("x\n" * 500, encoding="utf-8")
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("file dev_docs/pitfalls.md exceeds", checked.stderr)

    def test_scratch_is_ignored_in_existing_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            subprocess.run(["git", "init", "-q", str(target)], check=True)
            (target / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
            self.bootstrap(directory)
            draft = target / ".scratch" / "governance" / "brief.json"
            draft.parent.mkdir(parents=True)
            draft.write_text("{}", encoding="utf-8")
            status = subprocess.run(["git", "-C", str(target), "status", "--porcelain", "--untracked-files=all"], text=True, capture_output=True, check=True)
            self.assertNotIn(".scratch/governance", status.stdout)
            self.assertIn("?? .scratch/.gitignore", status.stdout)
            self.assertEqual((target / ".gitignore").read_text(encoding="utf-8"), "node_modules/\n")

    def run_commit_hook(self, target: Path, message: str) -> subprocess.CompletedProcess:
        message_file = target / ".scratch" / "COMMIT_MSG"
        message_file.write_text(message, encoding="utf-8")
        return subprocess.run(["sh", str(target / ".githooks/commit-msg"), str(message_file)], cwd=target, text=True, capture_output=True)

    def test_structured_commit_module_is_opt_in(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            self.assertFalse((target / ".githooks/commit-msg").exists())
            self.assertNotIn("WHAT:", (target / "dev_docs/README.md").read_text(encoding="utf-8"))

    def test_structured_commit_hook_enforces_required_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory, commit_format="structured")
            hook = target / ".githooks/commit-msg"
            self.assertTrue(hook.stat().st_mode & 0o111)
            readme = (target / "dev_docs/README.md").read_text(encoding="utf-8")
            self.assertIn("WHAT:", readme)
            self.assertIn("CI", readme)
            complete = "feat: add export\n\nWHAT: add csv export\nWHY: users asked\nVERIFY: export tests pass\n"
            self.assertEqual(self.run_commit_hook(target, complete).returncode, 0)
            missing = self.run_commit_hook(target, "feat: add export\n\nWHAT: add csv export\nWHY: users asked\n")
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("VERIFY", missing.stderr)
            empty = self.run_commit_hook(target, "fix: x\n\nWHAT:\nWHY: y\nVERIFY: z\n")
            self.assertNotEqual(empty.returncode, 0)
            self.assertIn("WHAT", empty.stderr)
            commented = self.run_commit_hook(target, "fix: x\n\n# WHAT: a\n# WHY: b\n# VERIFY: c\n")
            self.assertNotEqual(commented.returncode, 0)
            for exempt in ("fixup! feat: add export\n", "squash! feat: add export\n"):
                self.assertEqual(self.run_commit_hook(target, exempt).returncode, 0, exempt)
            for not_exempt in ("amend! feat: add export\n\nrewritten body\n", "Merge stuff: no fields\n", "Revert something\n"):
                self.assertNotEqual(self.run_commit_hook(target, not_exempt).returncode, 0, not_exempt)
            scissors = "feat: x\n# ------------------------ >8 ------------------------\nWHAT: a\nWHY: b\nVERIFY: c\n"
            self.assertNotEqual(self.run_commit_hook(target, scissors).returncode, 0)

    def git_project(self, directory: str) -> Path:
        target = self.bootstrap(directory, commit_format="structured")
        subprocess.run(["git", "init", "-q", str(target)], check=True)
        for key, value in (("user.name", "t"), ("user.email", "t@t"), ("core.hooksPath", ".githooks")):
            subprocess.run(["git", "-C", str(target), "config", key, value], check=True)
        self.git(target, "add", "-A")
        self.git(target, "commit", "-q", "-m", "init", "-m", "WHAT: a\nWHY: b\nVERIFY: c")
        return target

    def git(self, target: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(target), *args], text=True, capture_output=True, check=check)

    def test_structured_commit_exemptions_follow_git_state(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.git_project(directory)
            fields = "WHAT: a\nWHY: b\nVERIFY: c"
            self.git(target, "checkout", "-q", "-b", "side")
            (target / "side.txt").write_text("side\n", encoding="utf-8")
            self.git(target, "add", "side.txt")
            self.git(target, "commit", "-q", "-m", "side", "-m", fields)
            self.git(target, "checkout", "-q", "-")
            (target / "main.txt").write_text("main\n", encoding="utf-8")
            self.git(target, "add", "main.txt")
            self.git(target, "commit", "-q", "-m", "main", "-m", fields)
            merged = self.git(target, "merge", "--no-ff", "--no-edit", "side", check=False)
            self.assertEqual(merged.returncode, 0, merged.stderr)
            self.git(target, "revert", "--no-commit", "HEAD~1")
            reverted = self.git(target, "commit", "--no-edit", check=False)
            self.assertEqual(reverted.returncode, 0, reverted.stderr)
            self.git(target, "revert", "--no-commit", "HEAD")
            reapplied = self.git(target, "commit", "--no-edit", check=False)
            self.assertEqual(reapplied.returncode, 0, reapplied.stderr)

    def test_scratch_ignore_rule_survives_clone(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.git_project(directory)
            clone = Path(directory) / "clone"
            subprocess.run(["git", "clone", "-q", str(target), str(clone)], check=True)
            draft = clone / ".scratch" / "governance" / "brief.json"
            draft.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text("{}", encoding="utf-8")
            status = self.git(clone, "status", "--porcelain", "--untracked-files=all")
            self.assertNotIn(".scratch", status.stdout)

    def test_repository_passes_its_own_governance_check(self):
        checked = self.run_check(ROOT)
        self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_only_real_git_hook_is_generated(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            self.assertEqual(sorted(p.name for p in (target / ".githooks").iterdir()), ["pre-push"])

    def test_generation_requires_confirmation_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            source = Path(directory) / "brief.json"
            brief(source)
            refused = subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source)], text=True, capture_output=True)
            self.assertNotEqual(refused.returncode, 0)
            target.mkdir()
            existing = target / "AGENTS.md"
            existing.write_text("keep me\n", encoding="utf-8")
            generated = subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], text=True, capture_output=True)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            self.assertEqual(existing.read_text(encoding="utf-8"), "keep me\n")

    def test_generation_rejects_incomplete_caps_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            source = Path(directory) / "brief.json"
            brief(source, caps={"active_plans": 3})
            result = subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("caps", result.stderr)
            self.assertFalse(target.exists())

    def run_bootstrap(self, directory: str, raw_brief: str, *flags: str) -> tuple[subprocess.CompletedProcess, Path]:
        target = Path(directory) / "project"
        source = Path(directory) / "brief.json"
        source.write_text(raw_brief, encoding="utf-8")
        result = subprocess.run(["python3", *flags, str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], text=True, capture_output=True)
        return result, target

    def test_generation_rejects_invalid_values_before_writing(self):
        cases = {
            "bool cap": {"caps": {**CAPS, "product_lines": True}},
            "string cap": {"caps": {**CAPS, "engineering_lines": "1100"}},
            "float cap": {"caps": {**CAPS, "file_lines": 3.9}},
            "negative cap": {"caps": {**CAPS, "constraint_files": -1}},
            "zero cap": {"caps": {**CAPS, "active_plans": 0}},
            "null text": {"purpose": None},
            "bool text": {"platform": False},
            "non-string list item": {"users": [None]},
            "multiline text": {"problem": "line one\nline two"},
            "carriage return": {"purpose": "a\rb"},
            "unicode line separator": {"users": ["a\u2028b"]},
            "unknown commit format": {"commit_format": "conventional"},
            "multiline list item": {"users": ["a\n# Injected heading"]},
            "blank list item": {"future_constraints": [" "]},
        }
        for name, override in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                source = Path(directory) / "seed.json"
                brief(source, **override)
                result, target = self.run_bootstrap(directory, source.read_text(encoding="utf-8"))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("invalid brief", result.stderr)
                self.assertFalse(target.exists())

    def test_generation_requires_commit_format(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "seed.json"
            brief(source)
            data = json.loads(source.read_text(encoding="utf-8"))
            del data["commit_format"]
            result, target = self.run_bootstrap(directory, json.dumps(data))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("commit_format", result.stderr)
            self.assertFalse(target.exists())

    def test_generation_rejects_non_object_brief(self):
        for raw in ("null", "[]", json.dumps("project_name purpose")):
            with self.subTest(raw), tempfile.TemporaryDirectory() as directory:
                result, target = self.run_bootstrap(directory, raw)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(target.exists())

    def test_placeholders_in_values_are_kept_literally(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory, purpose="see {{non_goals}}")
            product_brief = (target / "dev_docs/product/brief.md").read_text(encoding="utf-8")
            self.assertIn("see {{non_goals}}", product_brief)

    def test_generation_runs_in_isolated_python_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "seed.json"
            brief(source)
            result, _ = self.run_bootstrap(directory, source.read_text(encoding="utf-8"), "-I")
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_existing_hook_mode_is_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            hook = target / ".githooks" / "pre-push"
            hook.parent.mkdir(parents=True)
            hook.write_text("echo mine\n", encoding="utf-8")
            hook.chmod(0o600)
            self.bootstrap(directory)
            self.assertEqual(hook.stat().st_mode & 0o777, 0o600)
            self.assertEqual(hook.read_text(encoding="utf-8"), "echo mine\n")

    def test_each_confirmed_fact_is_written_once(self):
        with tempfile.TemporaryDirectory() as directory:
            text = self.generated_markdown(self.bootstrap(directory))
            marks = ("PURPOSE-MARK", "PROBLEM-MARK", "USER-MARK", "OUTCOME-MARK", "NONGOAL-MARK", "FUTURE-MARK",
                     "PLATFORM-MARK", "LANGUAGE-MARK", "HOST-MARK", "MACHINE-MARK", "HUMAN-MARK")
            for mark in marks:
                self.assertEqual(text.count(mark), 1, mark)

    def test_unknown_values_are_listed_as_unresolved(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory, platform="unknown")
            self.assertNotIn("unknown", self.generated_markdown(target))
            product_brief = (target / "dev_docs/product/brief.md").read_text(encoding="utf-8")
            self.assertIn("## 待确认", product_brief)
            self.assertIn("- 平台", product_brief.split("## 待确认", 1)[1])

    def test_machine_and_human_rules_are_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            readme = (self.bootstrap(directory) / "dev_docs/README.md").read_text(encoding="utf-8")
            self.assertIn("MACHINE-MARK", readme)
            self.assertIn("HUMAN-MARK", readme)

    def test_future_constraints_have_a_routed_home(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            self.assertIn("FUTURE-MARK", (target / "dev_docs/product/future-constraints.md").read_text(encoding="utf-8"))
            readme = (target / "dev_docs/README.md").read_text(encoding="utf-8")
            self.assertIn("product/future-constraints.md", readme)
            self.assertNotIn("architecture/", readme)

    def test_checker_rejects_missing_required_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            (target / "dev_docs/product/non-goals.md").unlink()
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("missing required file: dev_docs/product/non-goals.md", checked.stderr)

    def test_checker_caps_do_not_depend_on_parent_directory_names(self):
        for parent in ("reference", "product"):
            with self.subTest(parent=parent), tempfile.TemporaryDirectory() as directory:
                target = self.bootstrap(directory, name=f"{parent}/project")
                (target / "dev_docs/decisions.md").write_text("x\n" * 2000, encoding="utf-8")
                checked = self.run_check(target)
                self.assertNotEqual(checked.returncode, 0)
                self.assertIn("engineering docs", checked.stderr)
                self.assertIn("dev_docs/decisions.md exceeds", checked.stderr)

    def test_checker_limits_default_context_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            with (target / "AGENTS.md").open("a", encoding="utf-8") as handle:
                handle.write("x\n" * 200)
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("entry", checked.stderr)

    def test_checker_reports_unreadable_file_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            (target / "dev_docs/diagram.png").write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe")
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertNotIn("Traceback", checked.stderr)
            self.assertIn("not valid UTF-8: dev_docs/diagram.png", checked.stderr)

    def test_checker_reports_non_utf8_entry_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            with (target / "AGENTS.md").open("ab") as handle:
                handle.write(b"\xff\xfe")
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("not valid UTF-8: AGENTS.md", checked.stderr)

    def test_checker_reports_unreadable_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            hidden = target / "dev_docs" / "hidden"
            hidden.mkdir()
            for index in range(20):
                (hidden / f"{index}.md").write_text("x\n", encoding="utf-8")
            secret = target / "dev_docs" / "secret.md"
            secret.write_text("x\n", encoding="utf-8")
            hidden.chmod(0)
            secret.chmod(0)
            try:
                checked = self.run_check(target)
            finally:
                hidden.chmod(0o755)
                secret.chmod(0o644)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("cannot read directory: dev_docs/hidden", checked.stderr)
            self.assertIn("cannot read: dev_docs/secret.md", checked.stderr)
            self.assertNotIn("UTF-8: dev_docs/secret.md", checked.stderr)

    def test_checker_allows_symlinked_directory_in_uncapped_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            outside = Path(directory) / "vendor"
            outside.mkdir()
            (target / "dev_docs" / "reference").mkdir()
            (target / "dev_docs" / "reference" / "vendor").symlink_to(outside, target_is_directory=True)
            checked = self.run_check(target)
            self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_checker_rejects_symlinked_directories(self):
        for area in ("dev_docs", "plans"):
            with self.subTest(area=area), tempfile.TemporaryDirectory() as directory:
                target = self.bootstrap(directory)
                outside = Path(directory) / "outside"
                outside.mkdir()
                for index in range(4):
                    (outside / f"{index}.md").write_text("x\n" * 500, encoding="utf-8")
                (target / area / "linked").symlink_to(outside, target_is_directory=True)
                checked = self.run_check(target)
                self.assertNotEqual(checked.returncode, 0)
                self.assertIn(f"symlinked directory: {area}/linked", checked.stderr)

    def test_checker_rejects_too_many_plans_and_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            plans = target / "plans"
            for index in range(4):
                (plans / f"{index}.md").write_text("plan\n", encoding="utf-8")
            (plans / "archive").mkdir()
            (plans / "done").mkdir()
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("active plan count", checked.stderr)
            self.assertIn("forbidden archive directory exists: plans/archive", checked.stderr)
            self.assertIn("forbidden archive directory exists: plans/done", checked.stderr)

    def test_checker_counts_plans_in_subdirectories(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            old = target / "plans" / "old"
            old.mkdir()
            for index in range(4):
                (old / f"{index}.md").write_text("plan\n", encoding="utf-8")
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("active plan count 4", checked.stderr)

    def test_structured_commit_exempts_conflicted_cherry_pick(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.git_project(directory)
            shared = target / "shared.txt"
            self.git(target, "checkout", "-q", "-b", "upstream")
            shared.write_text("upstream\n", encoding="utf-8")
            self.git(target, "add", "shared.txt")
            self.git(target, "commit", "-q", "--no-verify", "-m", "upstream change without fields")
            self.git(target, "checkout", "-q", "-")
            shared.write_text("local\n", encoding="utf-8")
            self.git(target, "add", "shared.txt")
            self.git(target, "commit", "-q", "-m", "local", "-m", "WHAT: a\nWHY: b\nVERIFY: c")
            self.assertNotEqual(self.git(target, "cherry-pick", "upstream", check=False).returncode, 0)
            shared.write_text("resolved\n", encoding="utf-8")
            self.git(target, "add", "shared.txt")
            continued = self.git(target, "-c", "core.editor=true", "cherry-pick", "--continue", check=False)
            self.assertEqual(continued.returncode, 0, continued.stderr)

    def test_config_records_only_caps_and_commit_format(self):
        for commit_format in ("none", "structured"):
            with self.subTest(commit_format), tempfile.TemporaryDirectory() as directory:
                target = self.bootstrap(directory, commit_format=commit_format)
                config = json.loads((target / ".governance.json").read_text(encoding="utf-8"))
                self.assertEqual(config, {"version": 1, "caps": CAPS, "commit_format": commit_format})

    def test_checker_requires_scratch_ignore_and_configured_commit_hook(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory, commit_format="structured")
            (target / ".scratch/.gitignore").unlink()
            (target / ".githooks/commit-msg").unlink()
            checked = self.run_check(target)
            self.assertIn("missing required file: .scratch/.gitignore", checked.stderr)
            self.assertIn("missing required file: .githooks/commit-msg", checked.stderr)

    def test_checker_rejects_config_without_valid_commit_format(self):
        for value in (None, "unknown"):
            with self.subTest(value), tempfile.TemporaryDirectory() as directory:
                target = self.bootstrap(directory)
                config_path = target / ".governance.json"
                config = json.loads(config_path.read_text(encoding="utf-8"))
                if value is None:
                    del config["commit_format"]
                else:
                    config["commit_format"] = value
                config_path.write_text(json.dumps(config), encoding="utf-8")
                checked = self.run_check(target)
                self.assertNotEqual(checked.returncode, 0)
                self.assertIn("commit_format", checked.stderr)
                self.assertNotIn("invalid .governance.json: 'commit_format'", checked.stderr)

    def test_generation_does_not_write_through_dangling_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            target.mkdir()
            outside = Path(directory) / "outside.md"
            (target / "AGENTS.md").symlink_to(outside)
            source = Path(directory) / "seed.json"
            brief(source)
            result, _ = self.run_bootstrap(directory, source.read_text(encoding="utf-8"))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("not a regular file", result.stderr)
            self.assertFalse(outside.exists())
            self.assertFalse((target / "CLAUDE.md").exists())

    def test_generation_rejects_directory_in_place_of_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            (target / "AGENTS.md").mkdir(parents=True)
            source = Path(directory) / "seed.json"
            brief(source)
            result, _ = self.run_bootstrap(directory, source.read_text(encoding="utf-8"))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("not a regular file", result.stderr)
            self.assertFalse((target / "CLAUDE.md").exists())

    def test_config_ignores_unknown_cap_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory, caps={**CAPS, "notes": ["x"]})
            config = json.loads((target / ".governance.json").read_text(encoding="utf-8"))
            self.assertEqual(config["caps"], CAPS)

    def test_checker_requires_executable_commit_hook(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory, commit_format="structured")
            (target / ".githooks/commit-msg").chmod(0o644)
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("not executable: .githooks/commit-msg", checked.stderr)

    def test_checker_requires_scratch_ignore_rules(self):
        for content in ("", "*\n", "!.gitignore\n"):
            with self.subTest(content), tempfile.TemporaryDirectory() as directory:
                target = self.bootstrap(directory)
                (target / ".scratch/.gitignore").write_text(content, encoding="utf-8")
                checked = self.run_check(target)
                self.assertNotEqual(checked.returncode, 0)
                self.assertIn(".scratch/.gitignore must contain", checked.stderr)

    def test_generation_rejects_blocked_paths_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            target.mkdir()
            (target / "dev_docs").write_text("not a directory\n", encoding="utf-8")
            source = Path(directory) / "seed.json"
            brief(source)
            result, _ = self.run_bootstrap(directory, source.read_text(encoding="utf-8"))
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("dev_docs", result.stderr)
            self.assertFalse((target / "AGENTS.md").exists())

    def test_scripts_import_only_the_standard_library(self):
        allowed = {"__future__", "argparse", "json", "os", "re", "sys", "pathlib", "check_governance"}
        for script in sorted((ROOT / "scripts").glob("*.py")):
            tree = ast.parse(script.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                else:
                    continue
                for name in names:
                    self.assertIn(name.split(".")[0], allowed, f"{script.name} imports {name}")

    def test_checker_ignores_hidden_tool_files_but_caps_hidden_markdown(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            (target / "dev_docs/.DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1\x00\xff\xfe")
            (target / "dev_docs/product/.non-goals.md.swp").write_bytes(b"\xff" + b"x\n" * 1000)
            checked = self.run_check(target)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            (target / "dev_docs/.hidden").mkdir()
            (target / "dev_docs/.hidden/rules.md").write_text("x\n" * 1000, encoding="utf-8")
            (target / "dev_docs/.pitfalls.md").write_text("x\n" * 1000, encoding="utf-8")
            checked = self.run_check(target)
            self.assertIn("file dev_docs/.hidden/rules.md exceeds", checked.stderr)
            self.assertIn("file dev_docs/.pitfalls.md exceeds", checked.stderr)

    def test_checker_requires_plans_and_executable_pre_push(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            (target / "plans/.gitkeep").unlink()
            (target / "plans").rmdir()
            (target / ".githooks/pre-push").chmod(0o644)
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("missing required directory: plans", checked.stderr)
            self.assertIn("not executable: .githooks/pre-push", checked.stderr)
            (target / ".githooks/pre-push").unlink()
            self.assertIn("missing required file: .githooks/pre-push", self.run_check(target).stderr)

    def test_empty_users_are_listed_as_unresolved(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory, users=[])
            product_brief = (target / "dev_docs/product/brief.md").read_text(encoding="utf-8")
            self.assertIn("- 用户", product_brief.split("## 待确认", 1)[1])
            self.assertNotIn("暂无", product_brief.split("## 待确认", 1)[0])

    def test_generation_rejects_non_utf8_brief_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            source = Path(directory) / "brief.json"
            source.write_bytes(b'{"project_name": "\xff"}')
            result = subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("cannot read brief", result.stderr)
            self.assertFalse(target.exists())

    def test_checker_requires_entry_files_and_pre_push_to_be_wired(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            (target / "CLAUDE.md").write_text("# My notes\nSee AGENTS.md for rules.\n", encoding="utf-8")
            (target / "AGENTS.md").write_text("# Agents\nuse pnpm\n", encoding="utf-8")
            (target / ".githooks/pre-push").write_text("#!/bin/sh\n# scripts/check_governance.py\nnpm test\n", encoding="utf-8")
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("CLAUDE.md does not import AGENTS.md", checked.stderr)
            self.assertIn("AGENTS.md does not link dev_docs/README.md", checked.stderr)
            self.assertIn(".githooks/pre-push does not mention scripts/check_governance.py", checked.stderr)
            (target / "CLAUDE.md").write_text("# My notes\n@AGENTS.md\n", encoding="utf-8")
            (target / "AGENTS.md").write_text("# Agents\nRead dev_docs/README.md first.\n", encoding="utf-8")
            (target / ".githooks/pre-push").write_text("#!/bin/sh\nnpm test\npython3 scripts/check_governance.py .\n", encoding="utf-8")
            checked = self.run_check(target)
            self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_generation_explains_how_to_wire_skipped_entry_files_and_hooks(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            (target / ".githooks").mkdir(parents=True)
            for relative in ("CLAUDE.md", "AGENTS.md", ".githooks/pre-push", ".githooks/commit-msg"):
                (target / relative).write_text("mine\n", encoding="utf-8")
            source = Path(directory) / "brief.json"
            brief(source, commit_format="structured")
            generated = subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], text=True, capture_output=True)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            notes = generated.stdout.split("wire these existing files in by hand", 1)[1]
            for relative in ("CLAUDE.md", "AGENTS.md", ".githooks/pre-push", ".githooks/commit-msg"):
                self.assertIn(f"  - {relative}: ", notes)
            self.assertNotIn("wire these", subprocess.run(["python3", str(BOOTSTRAP), str(Path(directory) / "fresh"), "--brief", str(source), "--confirmed"], text=True, capture_output=True).stdout)

    def test_wiring_check_accepts_legitimate_entry_file_forms(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            (target / "AGENTS.md").write_text("# Read dev_docs/README.md first\n", encoding="utf-8")
            for content in ("\ufeff@AGENTS.md\n", "@./AGENTS.md\n"):
                (target / "CLAUDE.md").write_text(content, encoding="utf-8")
                checked = self.run_check(target)
                self.assertEqual(checked.returncode, 0, checked.stderr)
            (target / "CLAUDE.md").unlink()
            (target / "CLAUDE.md").symlink_to("AGENTS.md")
            checked = self.run_check(target)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            (target / "CLAUDE.md").unlink()
            (target / "CLAUDE.md").write_text("# Read dev_docs/README.md first\n", encoding="utf-8")
            (target / "AGENTS.md").unlink()
            (target / "AGENTS.md").symlink_to("CLAUDE.md")
            checked = self.run_check(target)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            (target / "AGENTS.md").unlink()
            (target / "AGENTS.md").write_text("```\nsee dev_docs/README.md\n```\n", encoding="utf-8")
            for content in ("```\n@AGENTS.md\n```\n", "~~~\n@AGENTS.md\n~~~\n", "```md\n```python\n@AGENTS.md\n```\n"):
                (target / "CLAUDE.md").write_text(content, encoding="utf-8")
                self.assertIn("CLAUDE.md does not import AGENTS.md", self.run_check(target).stderr, content)
            for content in ("````\n```\n````\n@AGENTS.md\n", "    ```\n@AGENTS.md\n"):
                (target / "CLAUDE.md").write_text(content, encoding="utf-8")
                checked = self.run_check(target)
                self.assertEqual(checked.returncode, 0, content + checked.stderr)

    def test_checker_reports_unreadable_pre_push(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            (target / ".githooks/pre-push").write_bytes(b"#!/bin/sh\n# caf\xe9\nnpm test\n")
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("cannot read: .githooks/pre-push", checked.stderr)

    def test_generation_does_not_ask_to_wire_claude_symlinked_to_agents(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            target.mkdir()
            (target / "CLAUDE.md").write_text("mine\n", encoding="utf-8")
            (target / "AGENTS.md").symlink_to("CLAUDE.md")
            source = Path(directory) / "brief.json"
            brief(source)
            generated = subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], text=True, capture_output=True)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            self.assertNotIn("  - CLAUDE.md: ", generated.stdout)
            self.assertIn("  - AGENTS.md: ", generated.stdout)

    def generate(self, target: Path, source: Path) -> subprocess.CompletedProcess:
        return subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], text=True, capture_output=True)

    def test_generation_refuses_symlinked_directory_inside_target(self):
        with tempfile.TemporaryDirectory() as directory:
            target, shared = Path(directory) / "project", Path(directory) / "shared"
            target.mkdir()
            shared.mkdir()
            (target / "scripts").symlink_to(shared)
            source = Path(directory) / "brief.json"
            brief(source)
            result = self.generate(target, source)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("symlinked directory", result.stderr)
            self.assertEqual(list(shared.iterdir()), [])
            self.assertEqual(sorted(p.name for p in target.iterdir()), ["scripts"])
            (target / "scripts").unlink()
            (target / "dev_docs").mkdir()
            (target / "dev_docs/product").symlink_to(shared)
            result = self.generate(target, source)
            self.assertIn("symlinked directory", result.stderr)
            self.assertEqual(list(shared.iterdir()), [])

    def test_generation_reports_blocked_or_unwritable_target_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "brief.json"
            brief(source)
            (Path(directory) / "file").write_text("x", encoding="utf-8")
            result = self.generate(Path(directory) / "file" / "sub", source)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("not a directory", result.stderr)
            target = Path(directory) / "project"
            (target / "dev_docs").mkdir(parents=True)
            (target / "dev_docs").chmod(0o555)
            try:
                result = self.generate(target, source)
            finally:
                (target / "dev_docs").chmod(0o755)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("not writable", result.stderr)
            self.assertEqual(sorted(p.name for p in target.iterdir()), ["dev_docs"])
            (target / "dev_docs").chmod(0o644)  # not searchable: Python 3.9 raises on lstat below it
            try:
                result = self.generate(target, source)
            finally:
                (target / "dev_docs").chmod(0o755)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(sorted(p.name for p in target.iterdir()), ["dev_docs"])

    def test_regeneration_skips_existing_files_in_read_only_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            target = self.bootstrap(directory)
            read_only = [target / "dev_docs/product", target / "dev_docs"]
            for path in read_only:
                path.chmod(0o555)
            try:
                result = self.generate(target, Path(directory) / "brief.json")
            finally:
                for path in reversed(read_only):
                    path.chmod(0o755)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("created:\n  ", result.stdout)

    def repository_decisions(self) -> list[str]:
        text = (ROOT / "dev_docs/decisions.md").read_text(encoding="utf-8")
        decisions = text.split("\n## ")[1:]
        self.assertTrue(decisions, "dev_docs/decisions.md has no decisions to check")
        self.assertEqual(len(re.findall(r"^#{2,} ", text, re.MULTILINE)), len(decisions), "decisions must be ## headings")
        return decisions

    def test_repository_decisions_have_every_field(self):
        fields = ("问题", "决定", "理由", "放弃的替代方案", "影响", "推翻条件", "验证方式")
        for decision in self.repository_decisions():
            items = [line[2:].split("：", 1) for line in decision.splitlines() if line.startswith("- ")]
            self.assertEqual([item[0] for item in items], list(fields), decision.splitlines()[0])
            self.assertTrue(all(len(item) == 2 and item[1].strip() for item in items), decision.splitlines()[0])

    def test_repository_decisions_cite_existing_tests(self):
        defined = set(re.findall(r"def (test_\w+)\(", "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("*.py"))))
        for decision in self.repository_decisions():
            cited = re.findall(r"`(test_\w+)`", decision)
            self.assertEqual([name for name in cited if name not in defined], [], decision.splitlines()[0])

    def test_repository_hooks_match_generator(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import bootstrap_project
        finally:
            sys.path.pop(0)
        self.assertEqual((ROOT / ".githooks/pre-push").read_text(encoding="utf-8"), bootstrap_project.hook_text())
        self.assertEqual((ROOT / ".githooks/commit-msg").read_text(encoding="utf-8"), bootstrap_project.commit_hook_text())


if __name__ == "__main__":
    unittest.main()
