"""Black-box tests for a local $swarm board. No API, CLI agent, or real project edits."""

import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(os.getenv("SWARM_TEST_SCRIPT", Path(__file__).resolve().parents[1] / "swarm/scripts/board.py")).resolve()


class BoardTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="swarm trial ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "Bản nháp"
        self.project.mkdir()
        self.env = {**os.environ, "SWARM_STATE_DIR": str(self.root / "state"),
                    "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        self.board = self.run_command("new", "--goal", "Verify the visitor’s draft")["board"]

    def run_command(self, *args, expect_error=False, project=None, board=None):
        prefix = [] if args[0] == "new" else ["--board", board or self.board]
        result = subprocess.run(
            [sys.executable, "-B", SCRIPT, *prefix, *args],
            cwd=project or self.project, env=self.env, encoding="utf-8",
            capture_output=True, timeout=12,
        )
        info = (result.stdout or result.stderr).strip()
        self.assertEqual(result.returncode != 0, expect_error, (args, info))
        self.assertNotIn("Traceback", result.stderr)
        return json.loads(info)

    def test_completion_and_release_are_separate(self):
        self.run_command("configure", "--slots", "2")
        for index in range(3):
            self.run_command("queue", f"w{index}", f"Check passage {index}")
        for index in range(2):
            tag = f"w{index}"
            self.run_command("reserve", tag, "--effort", "medium")
            self.run_command("bind", tag, f"agent-{index}")
            self.run_command("report", tag, "Evidence recorded")
        self.assertEqual(self.run_command("status")["occupied"], 2)
        self.run_command("reserve", "w2", "--effort", "high", expect_error=True)
        self.run_command("close", "w0", "wrong-id", "wrong", expect_error=True)
        self.run_command("unreserve", "w1", expect_error=True)
        self.run_command("revise", "w0", "Retest with negation")
        self.run_command("report", "w0", "Opposing evidence retained")
        self.run_command("close", "w0", "agent-0", "Verified")
        self.run_command("reserve", "w2", "--effort", "high")
        self.assertEqual(self.run_command("status")["occupied"], 2)
        self.run_command("unreserve", "w2")
        self.assertEqual(self.run_command("status")["occupied"], 1)

    def test_concurrent_claims_and_reports_before_binding(self):
        self.run_command("configure", "--slots", "2")
        names = ["guide", "sources", "media", "editor", "other"]
        for name in names:
            self.run_command("queue", name, "Independent slice")
        def claim(name):
            result = subprocess.run(
                [sys.executable, "-B", SCRIPT, "--board", self.board, "reserve", name, "--effort", "high"],
                cwd=self.project, env=self.env, encoding="utf-8", capture_output=True, timeout=12)
            self.assertNotIn("Traceback", result.stderr)
            return result.returncode
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(claim, names))
        self.assertEqual(results.count(0), 2)
        active = [n for n,r in zip(names,results) if r == 0]
        self.run_command("report", active[0], "Early response")
        self.run_command("bind", active[0], "fast-worker")
        self.run_command("bind", active[1], "fast-worker", expect_error=True)
        self.run_command("close", active[0], "fast-worker", "Checked")
        self.assertEqual(self.run_command("status")["occupied"], 1)

    def test_direct_message_wakes_a_waiter(self):
        for name in ("captions", "sound"):
            self.run_command("queue", name, "Review local draft")
            self.run_command("reserve", name, "--effort", "high")
            self.run_command("bind", name, f"worker-{name}")
        start = self.run_command("read", "sound")["cursor"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            wait = pool.submit(self.run_command, "read", "sound", "--after", str(start), "--wait", "5")
            self.run_command("post", "captions", "lead", "Lead only")
            self.run_command("post", "captions", "sound", "Bản nháp · check 00:31")
            reply = wait.result(timeout=9)
        self.assertEqual([e["text"] for e in reply["events"]], ["Bản nháp · check 00:31"])
        self.run_command("post", "lead", "all", "Milestone saved")
        more = self.run_command("read", "sound", "--after", str(reply["cursor"]))
        self.assertEqual([e["text"] for e in more["events"]], ["Milestone saved"])
        self.assertFalse(self.run_command("read", "sound", "--after", str(more["cursor"]))["events"])
        self.assertIn("Lead only", [e["text"] for e in self.run_command("read", "all")["events"]])

    def test_conflicting_ownership_and_traversal(self):
        self.run_command("queue", "alpha", "Write docs", "--write", "Guide")
        self.run_command("queue", "beta", "One file", "--write", "guide/index.md")
        self.run_command("queue", "bad", "Escape", "--write", "../secret", expect_error=True)
        self.run_command("reserve", "alpha", "--effort", "xhigh")
        self.run_command("reserve", "beta", "--effort", "max", expect_error=True)
        self.run_command("unreserve", "alpha")
        self.run_command("reserve", "beta", "--effort", "max")
        self.run_command("reserve", "alpha", "--effort", "xhigh", expect_error=True)

    def test_project_and_run_isolation(self):
        another = self.root / "another"
        another.mkdir()
        self.run_command("status", project=another, expect_error=True)
        missing = str(self.root / "missing.db")
        self.run_command("status", board=missing, expect_error=True)
        self.assertFalse(Path(missing).exists())
        self.run_command("new", "--slots", "0", "--goal", "no slots", expect_error=True)
        other = self.run_command("new", "--slots", "1", "--goal", "new task")["board"]
        self.assertNotEqual(self.board, other)
        self.run_command("queue", "one", "First", board=other)
        self.run_command("queue", "two", "Second", board=other)
        self.run_command("reserve", "one", "--effort", "low", board=other)
        self.run_command("reserve", "two", "--effort", "high", board=other, expect_error=True)
        self.assertEqual(self.run_command("status")["tasks"], [])
        self.assertEqual(list(self.project.iterdir()), [])

    def test_recheck_new_link_on_reservation(self):
        outside = self.root / "unowned"
        outside.mkdir()
        self.run_command("queue", "review", "Check aliases", "--write", "notes/draft.md")
        link = self.project / "notes"
        if os.name == "nt":
            # A directory junction resolves outside the workspace and needs no developer mode.
            import _winapi
            _winapi.CreateJunction(str(outside), str(link))
            self.addCleanup(link.rmdir)
        else:
            link.symlink_to(outside, target_is_directory=True)
        self.run_command("reserve", "review", "--effort", "high", expect_error=True)
        self.assertEqual(self.run_command("status")["occupied"], 0)
        self.assertFalse((outside / "draft.md").exists())

    def test_timeouts_and_invalid_requests(self):
        self.assertEqual(self.run_command("read", "lead", "--wait", "0.15")["events"], [])
        self.run_command("read", "lead", "--wait", "61", expect_error=True)
        self.run_command("read", "lead", "--after", "-1", expect_error=True)
        self.run_command("queue", "all", "collision", expect_error=True)
        self.run_command("post", "lead", "unknown", "missing", expect_error=True)
        self.run_command("post", "unknown", "lead", "missing", expect_error=True)
        self.run_command("queue", "a", "work")
        self.run_command("report", "a", "unassigned", expect_error=True)
        self.assertEqual(self.run_command("status")["occupied"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
