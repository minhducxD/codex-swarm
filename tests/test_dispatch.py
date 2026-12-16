"""Synthetic dispatch, direct questions and handoffs. No model calls."""
from contextlib import closing
import json
import sqlite3
import unittest

import test_coordination as fixture


class DispatchTest(unittest.TestCase):
    setUp = fixture.CoordinationTest.setUp
    cli = fixture.CoordinationTest.cli
    start = fixture.CoordinationTest.start
    bind = fixture.CoordinationTest.bind
    close = fixture.CoordinationTest.close
    denied = fixture.CoordinationTest.denied
    alerts = fixture.CoordinationTest.alerts

    def plan(self, n=5, width=8):
        p = self.path.parent / "plan.json"
        groups = [{"group": f"topic{i}", "effort": "high" if i % 2 else "max",
                   "brief": f"Inspect unique dataset {i}",
                   "slices": {f"set{j}": f"Record range {j}" for j in range(width)}}
                  for i in range(n)]
        p.write_text(json.dumps(groups), encoding="utf-8-sig")
        return str(p)

    def test_no_team_size_target_and_exact_reuse(self):
        path = self.plan(5, 20)
        self.denied("research", "--plan", path)
        self.cli("configure", "--mode", "ultra")
        first = self.cli("research", "--plan", path)
        self.assertEqual(first["research_ready"], 100)
        self.assertEqual(first["recorded_binds"], 0)
        self.assertIn("refill", self.alerts())
        replay = self.cli("research", "--plan", path)
        self.assertEqual((len(replay["reused"]), replay["queued_names"]), (100, []))
        batch = self.cli("research", "--take", "auto")
        self.assertEqual(len(batch["reservations"]), 100)
        self.assertEqual(batch["unbound_reserved"], 100)
        self.assertEqual((batch["recorded_binds"], batch["open_threads"]), (0, 0))
        self.assertNotIn("refill", self.alerts())
        self.assertFalse(self.cli("research", "--take", "auto")["reservations"])

    def test_round_robin_limit_and_replacement(self):
        self.cli("configure", "--mode", "ultra", "--slots", "3", "--lead", "persistent")
        self.cli("research", "--plan", self.plan())
        first = self.cli("research", "--take", "2")
        self.assertEqual([m["name"] for m in first["reservations"]], ["topic0-set0", "topic1-set0"])
        for m in first["reservations"]:
            self.cli("bind", m["name"], "thread-" + m["name"])
            self.assertEqual(m["lead_at_reservation"], "persistent")
        self.assertEqual(first["reservations"][0]["spawn_args"]["reasoning_effort"], "max")
        self.cli("report", "topic0-set0", "findings")
        self.assertEqual(len(self.cli("research", "--take", "auto")["reservations"]), 1)
        self.assertFalse(self.cli("research", "--take", "10")["reservations"])
        self.assertNotIn("refill", self.alerts())
        self.close("topic0-set0")
        self.assertIn("refill", self.alerts())
        refill = self.cli("research", "--take", "auto")
        self.assertEqual(refill["research_ready"], 36)
        self.assertEqual([m["name"] for m in refill["reservations"]], ["topic3-set0"])
        self.assertEqual((refill["peak_open"], refill["open_threads"], refill["unbound_reserved"]), (2, 1, 2))
        self.assertEqual(self.cli("watch")["staffing"]["recorded_binds"], 2)
        self.cli("unreserve", "topic3-set0")
        self.cli("configure", "--mode", "balanced")
        self.denied("research", "--take", "1")
        self.assertNotIn("refill", self.alerts())

    def test_rate_limit_stops_dispatch_and_preserves_work(self):
        self.cli("configure", "--mode", "ultra")
        self.cli("research", "--plan", self.plan())
        self.cli("research", "--take", "1")
        self.cli("bind", "topic0-set0", "T0")
        self.cli("pulse", "topic0-set0", "quota", "HTTP 429")
        self.denied("research", "--take", "auto")
        self.assertIn("rate_limit", self.alerts())
        self.assertNotIn("refill", self.alerts())
        self.assertEqual(self.cli("research")["research_ready"], 39)
        self.cli("recover", "topic0-set0", "retry", "verified resume", "--thread", "T0")
        self.cli("research", "--resume", "host has capacity again")
        self.assertEqual(self.cli("research", "--take", "1")["research_ready"], 38)
        self.cli("research", "--hold", "rate limit outside a worker")
        self.denied("research", "--take", "2")
        self.assertEqual(self.cli("research")["recorded_binds"], 1)

    def test_duplicate_keys_and_rollback(self):
        self.cli("configure", "--mode", "ultra")
        path = self.path.parent / "bad.json"
        path.write_text('[{"group":"a","group":"b"}]', encoding="utf-8")
        self.denied("research", "--plan", str(path))
        self.cli("queue", "topic2-set0", "existing unrelated work")
        self.denied("research", "--plan", self.plan())
        self.assertEqual(self.cli("research")["queued"], 1)

    def peers(self):
        self.start("one")
        self.start("two")
        self.cli("report", "two", "complete")
        return self.cli("ask", "one", "two", "Which source?")["id"]

    def test_returned_peer_answers_without_reopening_work(self):
        number = self.peers()
        repeat = self.cli("ask", "one", "two", "Which source?")
        self.assertEqual(repeat, {"id": number, "reused": True})
        self.denied("wake", "two", str(number))
        target = self.cli("wake", "one", str(number))
        self.assertEqual(target["thread"], "thread-two")
        self.assertNotIn("Which source?", target["message"])
        self.assertEqual(self.cli("wake", "one", str(number))["action"], "inbox")
        nxt = self.cli("ask", "one", "two", "Which page?")["id"]
        self.assertEqual(self.cli("wake", "one", str(nxt))["action"], "inbox")
        inbox = self.cli("read", "two", "--after", str(nxt))
        self.assertEqual(len(inbox["questions"]), 2)
        self.assertNotIn("thread-two", str(inbox))
        self.denied("answer", "one", str(number), "pretend")
        for q in inbox["questions"]:
            self.cli("answer", "two", str(q["id"]), "appendix")
        self.denied("answer", "two", str(number), "duplicate")
        self.denied("wake", "one", str(nxt))
        self.assertNotIn("questions", self.cli("read", "one"))
        self.assertEqual(self.cli("read", "one")["events"][-1]["kind"], "answer")
        self.assertEqual(self.cli("watch")["members"]["two"]["phase"], "reported")

    def test_pause_quota_closed_and_fallback(self):
        number = str(self.peers())
        fixture.panel.record_request(self.path, dict(member="two", action="pause", text="",
                                                     version=0, nonce="f" * 32))
        self.denied("wake", "one", number)
        self.denied("answer", "two", number, "ignore hold")
        self.cli("escalate", "one", number)
        self.cli("escalate", "one", number)
        self.assertEqual(sum(e["kind"] == "escalate" for e in self.cli("read", "lead")["events"]), 1)
        self.assertIn("peer_question", self.alerts())
        self.close("two")
        self.denied("wake", "one", number)
        self.denied("answer", "lead", number, "ignore forwarded pause")
        hold = self.cli("read", "lead")["controls"][0]
        self.cli("ack", "lead", str(hold["id"]), "worker already ended")
        self.cli("answer", "lead", number, "checked directly")
        self.assertNotIn("peer_question", self.alerts())
        self.start("later")
        self.cli("pulse", "later", "quota", "fixture")
        self.denied("ask", "one", "later", "wake")
        self.denied("ask", "one", "two", "closed")
        self.denied("ask", "one", "one", "loop")
        self.denied("ask", "one", "all", "broadcast")

    def test_timeout_and_replacement_never_retarget(self):
        self.start("one")
        self.start("two")
        question = self.cli("ask", "one", "two", "details")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE peer_questions SET created=1")
        self.assertIn("peer_question", self.alerts())
        self.cli("pulse", "two", "quota", "fixture")
        self.cli("recover", "two", "replace", "ended", "--thread", "thread-two", "--ended")
        self.cli("bind", "two", "different-thread")
        self.denied("wake", "one", str(question["id"]))
        self.denied("answer", "two", str(question["id"]), "stale")
        self.assertNotIn("questions", self.cli("read", "two"))
        self.assertEqual(len(self.cli("read", "lead")["questions"]), 1)
        self.close("one")
        self.assertNotIn("questions", self.cli("read", "lead"))
