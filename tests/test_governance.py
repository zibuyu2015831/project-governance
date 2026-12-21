import json
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = ROOT / "scripts" / "bootstrap_project.py"
CHECK = ROOT / "scripts" / "check_governance.py"


def brief(path: Path) -> None:
    path.write_text(json.dumps({
        "project_name": "Example",
        "purpose": "Test project",
        "problem": "A real problem",
        "users": ["a user"],
        "first_outcome": "A useful result",
        "non_goals": ["unrelated work"],
        "platform": "macOS",
        "language": "Swift",
        "repository_host": "local",
        "existing_code": "none",
        "machine_checks": ["documentation limits"],
        "human_decisions": ["product scope"],
        "caps": {"product_lines": 850, "engineering_lines": 1100, "file_lines": 400, "constraint_files": 12, "active_plans": 3},
    }, ensure_ascii=False), encoding="utf-8")


class GovernanceTests(unittest.TestCase):
    def run_check(self, target: Path) -> subprocess.CompletedProcess:
        return subprocess.run(["python3", str(CHECK), str(target)], text=True, capture_output=True)

    def test_bootstrap_generates_and_check_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            source = Path(directory) / "brief.json"
            brief(source)
            result = subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            checked = self.run_check(target)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertTrue((target / "dev_docs/product/brief.md").is_file())
            self.assertTrue((target / ".githooks/pre-push").is_file())
            self.assertTrue((target / ".githooks/pre-push").stat().st_mode & 0o111)
            hook = subprocess.run(["sh", str(target / ".githooks/doc-limits.sh")], cwd=ROOT, text=True, capture_output=True)
            self.assertEqual(hook.returncode, 0, hook.stderr)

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

    def test_checker_rejects_too_many_plans_and_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            source = Path(directory) / "brief.json"
            brief(source)
            subprocess.run(["python3", str(BOOTSTRAP), str(target), "--brief", str(source), "--confirmed"], check=True)
            plans = target / "plans"
            for index in range(4):
                (plans / f"{index}.md").write_text("plan\n", encoding="utf-8")
            (plans / "archive").mkdir()
            checked = self.run_check(target)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("active plan count", checked.stderr)
            self.assertIn("archive", checked.stderr)


if __name__ == "__main__":
    unittest.main()
