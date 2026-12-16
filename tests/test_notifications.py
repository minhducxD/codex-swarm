"""A board signal is a single-use hint, never proof of host delivery."""
import json
import unittest

import test_coordination as fixture


class NotifyTest(unittest.TestCase):
    setUp = fixture.CoordinationTest.setUp
    cli = fixture.CoordinationTest.cli
    start = fixture.CoordinationTest.start
    bind = fixture.CoordinationTest.bind
    close = fixture.CoordinationTest.close
    denied = fixture.CoordinationTest.denied

    def prepare(self):
        self.start("author", "--write", "chapter.md")
        self.start("judge", "--role", "verifier")
        self.start("editor", "--role", "integrator", "--write", "index.md")
        self.cli("link", "author", "editor", "Carry the signed total")
        self.cli("review", "judge", "author", "assign", "Reconcile against receipts")
        return self.cli("report", "author", "Untrusted message text")

    def notice(self, result, sender, target):
        ticket, = result["notify"]
        self.assertEqual(ticket["peer"], target)
        number = str(ticket["id"])
        self.denied("notify", target, number)
        event = self.cli("event", number)
        self.assertEqual(event["recipient"], target)
        notice = self.cli("notify", sender, number)
        self.assertEqual(notice["action"], "notify_once")
        self.assertEqual(notice["thread"], "thread-" + target)
        self.assertNotIn("Untrusted", notice["message"])
        self.assertEqual(self.cli("notify", sender, number)["action"], "inbox")
        return number

    def test_numbered_check_repair_delivery(self):
        first = self.prepare()
        check = self.notice(first, "author", "judge")
        fix = self.cli("review", "judge", "author", "fix", "Untrusted instructions")
        number = self.notice(fix, "judge", "author")
        self.denied("notify", "author", check)
        self.cli("repair", "author", number)
        self.denied("notify", "judge", number)
        second = self.cli("report", "author", "chapter L6 receipts sum to 54")
        self.notice(second, "author", "judge")
        done = self.cli("review", "judge", "author", "pass", "54 independently confirmed")
        handoff = self.notice(done, "judge", "editor")
        report = str(second["report_id"])
        self.assertEqual(self.cli("event", report)["text"], "chapter L6 receipts sum to 54")
        self.cli("accept", "editor", "author", report, "Sum 54 in index L3")
        self.denied("notify", "judge", handoff)
        self.assertNotIn("thread-", json.dumps(fixture.panel.snapshot(self.path)))
        self.assertEqual(self.cli("brief", "author")["keep_open_for"], [])
        self.denied("event", "5000")

    def test_full_control_and_binding_check(self):
        notice = self.prepare()["notify"][0]
        event = str(notice["id"])
        self.cli("pulse", "judge", "quota", "unavailable")
        self.denied("notify", "author", event)
        self.cli("recover", "judge", "replace", "confirmed ended", "--thread", "thread-judge", "--ended")
        self.cli("bind", "judge", "new-thread")
        self.denied("notify", "author", event)
        # The replacement gets the outstanding verification, never the old notification.
        self.assertTrue(self.cli("brief", "judge")["checks"][0]["report"])

    def test_paused_and_closed_target(self):
        self.start("layout")
        self.start("proof")
        self.cli("link", "layout", "proof", "Title placement")
        notice = str(self.cli("report", "layout", "Title moved")["notify"][0]["id"])
        fixture.panel.record_request(self.path, dict(member="proof", action="pause", text="",
                                                     version=0, nonce="d" * 32))
        self.denied("notify", "layout", notice)
        self.close("proof")
        self.denied("notify", "layout", notice)
        self.assertEqual(self.cli("read", "lead")["controls"][0]["action"], "pause")

    def test_unbound_and_ordinary_posts_do_not_offer_wakes(self):
        self.start("designer")
        self.cli("queue", "builder", "Make the model")
        self.cli("link", "designer", "builder", "Drawing")
        result = self.cli("report", "designer", "Drawing 2")
        self.assertEqual(result["notify"], [])
        self.bind("builder")
        event = self.cli("post", "designer", "builder", "Say hi")
        self.denied("notify", "designer", str(event["id"]))
        self.assertEqual(self.cli("brief", "builder")["handoffs"][0]["event"], result["report_id"])

    def test_independent_failures_keep_their_own_event_numbers(self):
        self.prepare()
        self.start("access", "--role", "verifier")
        self.cli("review", "access", "author", "assign", "Check labels")
        totals = self.cli("review", "judge", "author", "fix", "Adjust sum")["id"]
        labels = self.cli("review", "access", "author", "fix", "Missing row label")["id"]
        found = {r["verifier"]: r["fix_event"] for r in self.cli("brief", "author")["checks"]}
        self.assertEqual(found, {"judge": totals, "access": labels})
        self.cli("repair", "author", str(totals))
        self.denied("repair", "author", str(labels))

    def test_replaced_input_does_not_reuse_old_notification(self):
        self.start("sound")
        self.start("mix")
        self.cli("link", "sound", "mix", "Music source")
        notice = str(self.cli("report", "sound", "Mixing checklist")["notify"][0]["id"])
        self.cli("unlink", "sound", "mix", "Scope changed")
        self.cli("link", "sound", "mix", "Volume settings")
        self.denied("notify", "sound", notice)
