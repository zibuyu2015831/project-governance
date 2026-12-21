import json
import subprocess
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
        }
        for name, override in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                source = Path(directory) / "seed.json"
                brief(source, **override)
                result, target = self.run_bootstrap(directory, source.read_text(encoding="utf-8"))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("invalid brief", result.stderr)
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
            (target / "dev_docs/pitfalls.md").unlink()
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("missing required file: dev_docs/pitfalls.md", checked.stderr)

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
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("active plan count", checked.stderr)
            self.assertIn("archive", checked.stderr)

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


if __name__ == "__main__":
    unittest.main()
