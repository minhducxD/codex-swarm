"""Black-box routing tests. Only the legacy fixture writes SQLite directly."""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(os.getenv("SWARM_TEST_SCRIPT", Path(__file__).resolve().parents[1] / "swarm/scripts/board.py")).resolve()


class ModeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="swarm modes ")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.project = root / "project"
        self.project.mkdir()
        self.state = root / "state"

    def cli(self, *args, fails=False):
        prefix = [] if args[0] == "new" else ["--board", self.board]
        result = subprocess.run(
            [sys.executable, "-B", SCRIPT, *prefix, *args], cwd=self.project,
            env={**os.environ, "SWARM_STATE_DIR": str(self.state), "PYTHONUTF8": "1"},
            capture_output=True, encoding="utf-8", timeout=12,
        )
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode != 0, fails, (args, result.stdout, result.stderr))
        if not fails:
            data = json.loads(result.stdout)
            if args[0] == "new":
                self.board = data["board"]
            return data

    def check_settings(self, data, mode, lead):
        self.assertEqual((data["mode"], data["lead"]), (mode, lead))
        self.assertIsInstance(data["guidance"], str)
        self.assertTrue(data["guidance"].strip())

    def check_route(self, task, effort=None, mode=None, basis=None):
        self.assertEqual((task["requested_effort"], task["mode_at_reservation"], task["basis"]),
                         (effort, mode, basis))

    def reserve(self, name, effort, mode, basis=None):
        extra = ["--basis", basis] if basis is not None else []
        result = self.cli("reserve", name, "--effort", effort, *extra)
        self.assertEqual(result["spawn_args"]["reasoning_effort"], effort)
        self.assertIs(result["spawn_args"]["fork_context"], False)
        self.check_route(result.get("task", result), effort, mode, basis)

    def test_modes_and_leads_accept_independent_efforts(self):
        for lead, efforts in (("selected", ("low", "ultra", "max", "high")),
                              ("persistent", ("medium", "xhigh", "high", "max"))):
            guidance = set()
            for mode, effort in zip(("quality", "balanced", "economy", "ultra"), efforts):
                with self.subTest(mode=mode, lead=lead, effort=effort):
                    new = self.cli("new", "--goal", "Review", "--mode", mode, "--lead", lead)
                    self.check_settings(new, mode, lead)
                    guidance.add(new["guidance"].strip())
                    self.cli("queue", "check", "Review draft")
                    self.reserve("check", effort, mode)
                    status = self.cli("status")
                    self.check_settings(status, mode, lead)
                    self.assertEqual(status["guidance"], new["guidance"])
                    self.check_route(status["tasks"][0], effort, mode)
                    self.assertEqual(status["tasks"][0]["lead_at_reservation"], lead)
            self.assertEqual(len(guidance), 4)

    def test_configuration_applies_to_future_reservations(self):
        self.check_settings(self.cli("new", "--goal", "Review"), "quality", "selected")
        self.check_settings(self.cli("status"), "quality", "selected")
        self.cli("queue", "first", "Check spelling")
        self.cli("queue", "second", "Review assumptions")
        self.reserve("first", "low", "quality", "One typo")
        self.cli("configure", "--lead", "persistent")
        self.check_settings(self.cli("status"), "quality", "persistent")
        self.cli("configure", "--mode", "economy")
        self.reserve("second", "max", "economy", "Complex dependencies")
        status = self.cli("status")
        self.check_settings(status, "economy", "persistent")
        tasks = {task["name"]: task for task in status["tasks"]}
        self.check_route(tasks["first"], "low", "quality", "One typo")
        self.check_route(tasks["second"], "max", "economy", "Complex dependencies")
        self.assertEqual(tasks["first"]["lead_at_reservation"], "selected")
        self.assertEqual(tasks["second"]["lead_at_reservation"], "persistent")
        self.cli("unreserve", "first")
        first = next(t for t in self.cli("status")["tasks"] if t["name"] == "first")
        self.assertEqual(first["state"], "queued")
        self.check_route(first)
        self.assertIsNone(first["lead_at_reservation"])
        self.reserve("first", "medium", "economy")

    def test_revision_keeps_recorded_effort_after_mode_change(self):
        self.cli("new", "--goal", "Inspect artwork", "--lead", "persistent")
        self.cli("queue", "design", "Assess the composition")
        self.reserve("design", "max", "quality", "Composition")
        self.cli("bind", "design", "native-thread")
        self.cli("report", "design", "First draft")
        self.cli("configure", "--mode", "balanced", "--lead", "selected")
        self.cli("revise", "design", "Inspect the mobile crop")
        self.cli("report", "design", "Mobile checked")
        closed = self.cli("close", "design", "native-thread", "Verified")
        self.check_route(closed, "max", "quality", "Composition")
        self.assertEqual(closed["lead_at_reservation"], "persistent")
        self.assertEqual(self.cli("status")["occupied"], 0)

    def test_invalid_requests_leave_task_available(self):
        self.cli("new", "--goal", "Review")
        self.cli("queue", "check", "Review draft")
        self.cli("configure", fails=True)
        self.cli("configure", "--mode", "fast", fails=True)
        self.cli("configure", "--lead", "auto", fails=True)
        self.cli("reserve", "check", fails=True)
        self.cli("reserve", "check", "--effort", "unsupported", "--basis", "Bad", fails=True)
        self.cli("reserve", "check", "--effort", "persistent", fails=True)
        status = self.cli("status")
        self.check_settings(status, "quality", "selected")
        self.assertEqual(status["occupied"], 0)
        self.assertEqual(status["tasks"][0]["state"], "queued")
        self.check_route(status["tasks"][0])
        self.reserve("check", "high", "quality")

    def test_legacy_board_preserves_claim_and_history(self):
        folder = self.state / hashlib.sha256(os.fsencode(self.project)).hexdigest()[:20]
        folder.mkdir(parents=True)
        self.board = folder / ("a" * 32 + ".db")
        with closing(sqlite3.connect(self.board)) as db, db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE board(project TEXT, path TEXT, goal TEXT, slots INTEGER);
                CREATE TABLE tasks(name TEXT PRIMARY KEY, brief TEXT, writes TEXT,
                    state TEXT DEFAULT 'queued', thread TEXT, reason TEXT);
                CREATE UNIQUE INDEX live_thread ON tasks(thread) WHERE state != 'closed';
                CREATE TABLE events(id INTEGER PRIMARY KEY, kind TEXT, sender TEXT,
                    recipient TEXT, text TEXT);
                INSERT INTO tasks VALUES('old','Edit docs','["docs"]','reserved','thread-1',NULL);
                INSERT INTO events VALUES(7,'post','old','lead','Started');
            """)
            db.execute("INSERT INTO board VALUES(?,?,?,?)",
                       (str(self.project), str(self.board), "Legacy", 2))

        before = self.cli("status")
        self.check_settings(before, "quality", "selected")
        self.assertIsNone(before["tasks"][0]["requested_effort"])
        self.cli("configure", "--mode", "balanced", "--lead", "persistent")
        self.cli("queue", "overlap", "Edit page", "--write", "docs/page.md")
        self.cli("reserve", "overlap", "--effort", "low", fails=True)
        self.cli("queue", "other", "Review")
        self.reserve("other", "high", "balanced")
        after = self.cli("status")
        self.check_settings(after, "balanced", "persistent")
        self.assertEqual(after["occupied"], 2)
        old = next(t for t in after["tasks"] if t["name"] == "old")
        self.assertEqual((old["state"], old["thread"], old["writes"]), ("reserved", "thread-1", ["docs"]))
        self.assertIsNone(old["requested_effort"])
        self.assertIn(dict(id=7, kind="post", sender="old", recipient="lead", text="Started"),
                      self.cli("read", "lead")["events"])
        self.assertIsNone(self.cli("configure", "--mode", "ultra")["slots"])
        self.cli("queue", "again", "EDIT DOCS.", "--write", "docs", fails=True)
        self.assertEqual(self.cli("status")["tasks"], after["tasks"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
