"""Offline tests for the actual generated project. Run with python3 -B tests/test_forge.py."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ForgeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.target = self.root / "project with spaces"

    def forge(self, tier="small", reject=False, **changes):
        values = json.loads((ROOT / f"tests/fixtures/values.{tier}.json").read_text())
        values.update(changes)
        path = self.root / "values.json"
        path.write_text(json.dumps(values))
        result = subprocess.run(
            ["bash", ROOT / "scripts/forge.sh", tier, path, self.target],
            capture_output=True, text=True, cwd=self.root,
            env={**os.environ, "TMPDIR": str(self.root)})
        self.assertEqual(result.returncode, int(reject), result.stderr)
        if reject:
            self.assertIn("forge.sh:", result.stderr)
            self.assertFalse((self.target / "CLAUDE.md").is_file() and
                             not (self.target / "CLAUDE.md").is_symlink())
        return self.target / ".claude"

    def test_both_tiers(self):
        for tier in ("small", "orchestrated"):
            with self.subTest(tier=tier):
                self.target = self.root / ("test " + tier)
                config = self.forge(tier)
                skills = {p.parent.name for p in config.glob("skills/*/SKILL.md")}
                expected = {"orchestrate-build", "join-review", "db-migration-review"}
                self.assertEqual(skills, expected if tier == "orchestrated" else {"build-loop"})
                settings = json.loads((config / "settings.json").read_text())
                self.assertIn("PostToolUse", settings["hooks"])
                for path in self.target.rglob("*"):
                    if not path.is_file():
                        continue
                    self.assertNotIn("{{", path.read_text(), str(path))
                    if path.suffix == ".sh" or path.name == "pre-commit":
                        self.assertTrue(path.stat().st_mode & 0o111)
                        subprocess.run(["bash", "-n", path], check=True)

    def test_regeneration_keeps_progress(self):
        self.forge()
        progress = self.target / "PROGRESS.md"
        progress.write_text("unfinished work")
        self.forge()
        self.assertEqual(progress.read_text(), "unfinished work")

    def test_gate_contract(self):
        for tier, gates in [("small", ["mcp-scan"]), ("orchestrated", []),
                            ("orchestrated", ["unknown"]), ("orchestrated", ["db-migration-review"] * 2)]:
            with self.subTest(gates=gates):
                self.forge(tier, reject=True, gates=gates)

    def test_no_formatter(self):
        cfg = self.forge(FORMAT_COMMAND="")
        self.assertFalse((cfg / "hooks/format.sh").exists())
        self.assertNotIn("PostToolUse", json.loads((cfg / "settings.json").read_text())["hooks"])

    def test_state_path(self):
        outside = self.root / "outside.md"
        outside.write_text("existing")
        for name in (str(outside), "../escape.md", "claude.md", "PLAN.md", "DESIGN.md",
                     "bad'name.md", ".git/config", "a/b.md"):
            with self.subTest(name=name):
                self.forge(reject=True, STATE_FILE=name)
                self.assertEqual(outside.read_text(), "existing")

    def test_linked_directory(self):
        self.target.mkdir()
        (self.target / ".claude").symlink_to(self.root)
        self.forge(reject=True)
        self.assertFalse((self.root / "settings.json").exists())

    def test_linked_file(self):
        self.target.mkdir()
        dest = self.root / "other"
        dest.write_text("existing")
        (self.target / "CLAUDE.md").symlink_to(dest)
        self.forge(reject=True)
        self.assertEqual(dest.read_text(), "existing")

    def test_empty_check(self):
        self.forge(reject=True, CHECK_COMMAND="  ")

    def test_invalid_concurrency(self):
        for cap in ("0", "-1", "many"):
            with self.subTest(cap=cap):
                self.forge("orchestrated", reject=True, MAX_PARALLEL=cap)

    def test_mixed_commit(self):
        self.forge("orchestrated", PRECOMMIT_TYPECHECK=False, LINT_STAGED_COMMAND="")
        def git(*args):
            subprocess.run(["git", *args], cwd=self.target, check=True)
        git("init", "-q")
        hook = self.target / ".githooks/pre-commit"
        for name, expected in [("DESIGN.md", 0), ("DESIGNXmd", 1)]:
            (self.target / name).write_text("sample")
            git("add", "PROGRESS.md", name)
            result = subprocess.run([hook], cwd=self.target, capture_output=True)
            self.assertEqual(result.returncode, expected, result.stderr)

    def test_write_guard(self):
        cfg = self.forge("orchestrated")
        hook = cfg / "hooks/guard-writes.sh"
        # Also run without jq, as on a fresh installation.
        (self.root / "python3").symlink_to(sys.executable)
        for path in (os.environ["PATH"], str(self.root)):
            for file, agent, code in [("PROGRESS.md", "worker", 2),
                                      ("PROGRESS.md", None, 0),
                                      ("src/main.py", "worker", 0),
                                      (".env", None, 2), (".env.example", None, 0),
                                      (None, "worker", 2)]:
                with self.subTest(path=path, file=file, agent=agent):
                    payload = {"agent_id": agent, "tool_input": {"file_path": file}}
                    result = subprocess.run([hook], input=json.dumps(payload), text=True,
                                            capture_output=True, env={"PATH": path})
                    self.assertEqual(result.returncode, code, result.stderr)

    def test_hardlink(self):
        self.target.mkdir()
        other = self.root / "other"
        other.write_text("existing")
        os.link(other, self.target / "PROGRESS.md")
        self.forge(reject=True)
        self.assertEqual(other.read_text(), "existing")

    def test_recovery_contract(self):
        cfg = self.forge("orchestrated")
        loop = (cfg / "skills/orchestrate-build/SKILL.md").read_text()
        self.assertNotIn("10 minutes is dead", loop)
        self.assertNotIn("cannot be running", loop)
        self.assertIn("confirm the original worker has stopped", loop)
        self.assertIn("run_in_background: false", loop)
        self.assertIn('isolation: "worktree"', loop)


if __name__ == "__main__":
    unittest.main()
