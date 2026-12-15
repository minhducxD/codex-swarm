"""Coordinator and worker protocol using disposable local boards and synthetic thread IDs."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPT = Path(os.getenv("SWARM_TEST_SCRIPT", Path(__file__).resolve().parents[1] / "swarm/scripts/board.py"))
sys.path.insert(0, str(SCRIPT.resolve().parent))
import board
import panel
sys.path.pop(0)


class CoordinationTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.dict(os.environ, SWARM_STATE_DIR=tmp.name)
        state.start()
        self.addCleanup(state.stop)
        self.path = None
        self.path = Path(self.cli("new", "--goal", "Test workflows")["board"])

    def cli(self, *args):
        base = ["--board", str(self.path)] if self.path else []
        with patch.object(sys, "argv", [str(SCRIPT), *base, *args]):
            return board.run(board.arguments())

    def denied(self, *args):
        with self.assertRaises(ValueError):
            self.cli(*args)

    def start(self, name, *args):
        self.cli("queue", name, "Work for " + name, *args)
        self.bind(name)

    def bind(self, name):
        self.cli("reserve", name, "--effort", "high")
        self.cli("bind", name, "thread-" + name, "--model", "test-model")

    def close(self, name):
        self.cli("close", name, "thread-" + name, "ended")

    def alerts(self):
        return {a["kind"] for a in self.cli("watch")["alerts"]}

    def test_membership_backward_read_and_compact_handoff(self):
        self.cli("channel", "create", "ui", "--topic", "Web")
        self.start("web", "--channel", "ui")
        self.start("data")
        self.denied("post", "data", "all", "not joined", "--channel", "ui")
        self.cli("post", "web", "all", "first", "--channel", "ui")
        self.cli("channel", "join", "ui", "--member", "data")
        self.cli("post", "web", "all", "later", "--channel", "ui")
        self.cli("channel", "leave", "ui", "--member", "data")
        self.cli("post", "web", "data", "direct", "--channel", "ui")
        self.cli("post", "lead", "all", "main")
        data = self.cli("read", "data")
        self.assertEqual([p["text"] for p in data["events"]], ["direct", "main"])
        self.assertEqual(len(self.cli("read", "data", "--channel", "ui")["events"]), 3)
        self.assertEqual(len(self.cli("read", "lead")["events"]), 3)
        self.cli("channel", "join", "ui", "--member", "data")
        self.cli("post", "web", "all", "new", "--channel", "ui")
        handoff = self.cli("context", "data")
        self.assertEqual([p["text"] for p in handoff["recent"]], ["direct", "main", "new"])
        self.assertTrue(handoff["can_follow_up"])
        self.assertEqual(handoff["goal"], "Test workflows")
        self.assertNotIn("cursor", handoff)
        self.assertEqual(self.cli("read", "data", "--after", str(data["cursor"]))["events"][0]["channel"], "ui")
        self.cli("channel", "archive", "ui")
        self.denied("post", "lead", "all", "no", "--channel", "ui")
        self.assertEqual(len(self.cli("read", "all", "--channel", "ui")["events"]), 4)
        self.assertEqual(self.cli("watch")["members"]["web"]["channel"], "main")

    def test_captain_and_delegation_cycles(self):
        self.cli("channel", "create", "east")
        self.cli("wave", "--member", "cap", "high", "one", "Own region",
                 "--member", "sub", "high", "two", "Own district")
        self.cli("team", "cap", "--role", "captain", "--channel", "east")
        self.cli("team", "sub", "--role", "captain", "--parent", "cap")
        self.denied("team", "cap", "--parent", "sub")
        self.denied("team", "cap", "--role", "worker")
        self.start("helper", "--parent", "sub")
        self.denied("report", "sub", "early")
        self.denied("unreserve", "cap")
        self.assertEqual(self.cli("watch")["members"]["helper"]["channel"], "east")
        self.cli("report", "helper", "district report")
        self.assertEqual(self.cli("read", "sub")["events"][-1]["text"], "district report")
        self.close("helper")
        self.cli("unreserve", "sub")
        self.cli("cancel", "sub", "unstarted")
        self.cli("unreserve", "cap")
        self.cli("cancel", "cap", "unstarted")
        self.assertEqual(self.cli("status")["occupied"], 0)

    def test_monitor_dependency_staleness_and_stall(self):
        self.start("a")
        self.start("b")
        self.denied("pulse", "a", "waiting", "loop", "--on", "a")
        self.cli("pulse", "a", "waiting", "needs numbers", "--on", "b")
        self.assertNotIn("stall", self.alerts())
        self.cli("pulse", "b", "blocked", "needs data", "--on", "a")
        self.assertTrue({"cycle", "blocked", "stall"} <= self.alerts())
        self.cli("pulse", "b", "working", "recovered")
        self.assertFalse(self.alerts())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE crew SET updated=1 WHERE name='b'")
        self.assertEqual(self.alerts(), {"check"})
        self.assertEqual(self.cli("read", "lead")["alerts"][0]["member"], "b")
        self.cli("post", "b", "lead", "still working")
        self.assertNotIn("check", self.alerts())
        self.cli("report", "b", "here are the numbers")
        self.assertIn("handoff", self.alerts())
        view = panel.snapshot(self.path)
        self.assertEqual(view["overview"], self.cli("watch"))
        self.assertNotIn("thread-b", str(view))

    def test_recheck_transfer_and_finish(self):
        self.start("writer")
        self.denied("queue", "bad", "judge", "--role", "verifier", "--write", "work")
        self.start("judge", "--role", "verifier")
        self.denied("review", "writer", "writer", "assign", "self")
        self.cli("review", "judge", "writer", "assign", "check evidence")
        self.denied("review", "judge", "writer", "pass", "early")
        self.denied("report", "judge", "skip")
        self.cli("report", "writer", "v1")
        self.assertIn("review", self.alerts())
        self.cli("review", "judge", "writer", "fix", "gap in evidence")
        self.denied("review", "judge", "writer", "pass", "ignore")
        self.assertIn("fix", self.alerts())
        self.cli("revise", "writer", "supply evidence")
        self.cli("report", "writer", "v2")
        self.cli("review", "judge", "writer", "pass", "checked")
        self.cli("report", "judge", "ready")
        self.close("judge")
        self.cli("revise", "writer", "another change")
        self.assertIn("transfer", self.alerts())
        self.cli("report", "writer", "v3")
        self.close("writer")
        self.denied("finish", "ignore new changes")
        self.start("next", "--role", "verifier")
        self.cli("review", "judge", "writer", "transfer", "next")
        self.cli("review", "next", "writer", "pass", "verified v3")
        self.cli("report", "next", "review complete")
        self.denied("finish", "early")
        self.close("next")
        self.cli("finish", "verified")
        self.assertTrue(panel.snapshot(self.path)["overview"]["finished"])
        self.cli("queue", "fresh", "new work")
        self.assertFalse(self.cli("watch")["finished"])

    def test_one_slot_and_interrupted_author(self):
        self.cli("configure", "--slots", "1")
        self.start("a")
        self.cli("queue", "v", "verify", "--role", "verifier")
        self.cli("review", "v", "a", "assign", "check evidence")
        self.denied("reserve", "v", "--effort", "low")
        self.close("a")
        self.bind("v")
        self.denied("review", "v", "a", "pass", "no report")
        self.cli("review", "v", "a", "fix", "missing")
        self.close("v")
        self.cli("rework", "a", "repair")
        self.denied("review", "v", "a", "withdraw", "skip after fix")
        self.bind("a")
        self.cli("report", "a", "new evidence")
        self.close("a")
        self.start("v2", "--role", "verifier")
        self.cli("review", "v", "a", "transfer", "v2")
        self.cli("review", "v2", "a", "pass", "checked")
        self.cli("report", "v2", "complete")
        self.close("v2")
        self.cli("finish", "accepted")

    def test_rework_after_stop_requires_authorization_and_accepts_new_controls(self):
        self.start("a")
        self.start("v", "--role", "verifier")
        self.cli("review", "v", "a", "assign", "check")
        self.cli("report", "a", "v1")
        version = 0
        def request(action):
            nonlocal version
            request = panel.record_request(self.path, dict(member="a", action=action,
                text="status?" if action == "message" else "", nonce=f"{version + 1:032x}", version=version))
            version = request["id"]
            self.cli("ack", "a", str(version), "received")
        request("stop")
        self.close("a")
        self.cli("review", "v", "a", "fix", "need v2")
        self.denied("rework", "a", "resume silently")
        self.cli("rework", "a", "user approved", "--resume-stopped")
        self.denied("review", "v", "a", "withdraw", "skip after v1")
        self.cli("reserve", "a", "--effort", "high")
        self.cli("bind", "a", "replacement")
        request("message")
        request("pause")
        self.denied("report", "a", "still paused")
        request("resume")
        request("stop")
        self.denied("report", "a", "stopped")

    def test_quota_recovery_and_reuse(self):
        self.start("worker")
        self.cli("post", "worker", "lead", "keep this")
        def recover(action, *args):
            return self.cli("recover", "worker", action, "host confirmed", "--thread", "thread-worker", *args)
        self.denied("recover", "worker", "retry", "premature", "--thread", "thread-worker")
        self.cli("pulse", "worker", "quota", "limit")
        self.assertIn("quota", self.alerts())
        self.denied("pulse", "worker", "working", "silently resumed")
        self.denied("report", "worker", "premature")
        self.denied("recover", "worker", "retry", "wrong", "--thread", "other")
        recover("retry")
        self.assertEqual(self.cli("status")["profiles"]["worker"]["model"], "test-model")
        self.cli("pulse", "worker", "quota", "new limit")
        recover("switch", "--model", "approved", "--effort", "medium")
        self.assertEqual(self.cli("status")["profiles"]["worker"]["model"], "approved")
        self.cli("pulse", "worker", "quota", "limit")
        self.denied("recover", "worker", "replace", "not ended", "--thread", "thread-worker")
        self.assertTrue(recover("replace", "--ended")["needs_bind"])
        self.assertNotIn("worker", self.cli("status")["profiles"])
        self.assertFalse(self.cli("context", "worker")["can_follow_up"])
        self.cli("bind", "worker", "replacement")
        self.assertIn("keep this", str(self.cli("context", "worker")))
        self.assertEqual(self.cli("status")["occupied"], 1)

    def test_panel_controls_and_withdrawal(self):
        self.start("v", "--role", "verifier")
        self.cli("queue", "a", "abandoned")
        self.cli("review", "v", "a", "assign", "check")
        self.denied("cancel", "a", "abandoned")
        self.cli("review", "v", "a", "withdraw", "never started")
        self.cli("cancel", "a", "abandoned")
        req = panel.record_request(self.path, dict(member="v", action="message", text="question",
                                                   nonce="n" * 32, version=0))
        self.assertIn("request", self.alerts())
        self.close("v")
        self.denied("finish", "skip")
        self.cli("ack", "lead", str(req["id"]), "answered")
        self.cli("finish", "done")

    def test_paraphrase_signals_all_modes(self):
        ask = "Which questions did people ask under video X?"
        for mode in ("quality", "ultra", "balanced", "economy"):
            self.path = None
            self.path = Path(self.cli("new", "--goal", "Compare modes")["board"])
            self.cli("queue", "viewer", "List viewer questions from video X", "--scope", "viewer")
            self.cli("configure", "--mode", mode, "--lead", "persistent")
            self.assertEqual(self.cli("similar", ask)["similar"][0]["owner"], "viewer")
            result = self.cli("wave", "--member", mode, "high", mode, ask)
            self.assertTrue(result["reservations"][0]["similar"])
            self.assertEqual(result["reservations"][0]["lead_at_reservation"], "persistent")

    def test_cancel_releases_exact_claim(self):
        self.cli("configure", "--mode", "ultra")
        self.cli("queue", "first", "Research the audience", "--scope", "audience")
        self.cli("cancel", "first", "never started")
        self.cli("queue", "second", "Research the audience", "--scope", "audience")
        self.bind("second")

    def test_legacy_read_then_upgrade(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            for table in ("crew", "channels", "areas", "subscriptions", "reviews", "completion", "recovery"):
                db.execute("DROP TABLE " + table)
        self.assertFalse(self.cli("watch")["members"])
        self.assertFalse(panel.snapshot(self.path)["overview"]["finished"])
        self.start("worker")
        self.assertEqual(self.cli("watch")["members"]["worker"]["phase"], "working")
