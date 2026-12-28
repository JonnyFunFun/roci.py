"""Policy tests using real, isolated Git histories."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from check_version import check_event, read_version


class VersionParsingTests(unittest.TestCase):
    def test_reads_literal_without_executing_module(self):
        self.assertEqual(read_version('raise RuntimeError()\n__version__ = "1.2.3rc1"'), "1.2.3rc1")
        self.assertEqual(read_version('__version__: str = "1.2.3"'), "1.2.3")

    def test_rejects_missing_dynamic_duplicate_and_invalid_versions(self):
        for source in (
            "", '__version__ = str(123)', '__version__ = 123',
            '__version__ = "1.0"\n__version__ = "2.0"',
            '__version__ = "not-a-version"', '__version__ = "v1.0.0"',
            '__version__ = "1.0.0\\ninjected=value"',
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                read_version(source)


class VersionHistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="roci version tests ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        previous = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, previous)
        self.env = patch.dict(os.environ, {
            "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.test",
            "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.test",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.git("init", "--initial-branch=master")
        self.first = self.commit("1.0.0")

    def git(self, *args):
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()

    def commit(self, version):
        (self.root / "roci.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")
        self.git("add", "roci.py")
        self.git("-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "Change")
        return self.git("rev-parse", "HEAD")

    def push(self, base, head):
        return check_event("push", {"before": base, "after": head}, "refs/heads/master")

    def test_initial_push_is_allowed(self):
        self.assertEqual(self.push("0" * 40, self.first), "1.0.0")

    def test_unchanged_version_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "still 1.0.0"):
            self.push(self.first, self.commit("1.0.0"))

    def test_compares_against_pre_push_tip_not_last_commit(self):
        self.commit("1.1.0")
        head = self.commit("1.1.0")
        self.assertEqual(self.push(self.first, head), "1.1.0")

    def test_compares_versions_semantically(self):
        with self.assertRaisesRegex(ValueError, "still 1.0.0"):
            self.push(self.first, self.commit("1.0.0.0"))

    def test_pr_compares_with_target_master(self):
        head = self.commit("1.1.0rc1")
        event = {"pull_request": {
            "base": {"ref": "master", "sha": self.first}, "head": {"sha": head},
        }}
        self.assertEqual(check_event("pull_request", event, "refs/pull/1/merge"), "1.1.0rc1")
        event["pull_request"]["head"]["sha"] = self.commit("1.0.0")
        with self.assertRaises(ValueError):
            check_event("pull_request", event, "refs/pull/1/merge")

    def test_reusing_another_commits_tag_is_rejected(self):
        self.git("-c", "tag.gpgsign=false", "tag", "v1.1.0", self.first)
        with self.assertRaisesRegex(ValueError, "another commit"):
            self.push(self.first, self.commit("1.1.0"))

    def test_manual_retry_accepts_same_commit_tag(self):
        self.git("-c", "tag.gpgsign=false", "tag", "-a", "v1.0.0", "-m", "Release")
        self.assertEqual(check_event("workflow_dispatch", {}, "refs/heads/master"), "1.0.0")

    def test_manual_release_from_develop_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "master"):
            check_event("workflow_dispatch", {}, "refs/heads/develop")


if __name__ == "__main__":
    unittest.main()
