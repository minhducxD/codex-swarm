"""Report handoffs on disposable boards, using synthetic threads and panel snapshots."""
from contextlib import closing
import sqlite3
import unittest
from uuid import uuid4

import test_coordination as fixture


class HandoffTest(unittest.TestCase):
    setUp = fixture.CoordinationTest.setUp
    cli = fixture.CoordinationTest.cli
    start = fixture.CoordinationTest.start
    bind = fixture.CoordinationTest.bind
    close = fixture.CoordinationTest.close
    denied = fixture.CoordinationTest.denied

    def pair(self):
        self.start("author")
        self.start("editor", "--role", "integrator")
        self.cli("link", "author", "editor", "verified totals")

    def after_cursor(self, name):
        cursor = self.cli("read", name)["cursor"]
        inbox = self.cli("read", name, "--after", str(cursor))
        self.assertEqual(inbox["events"], [])
        return inbox

    def alert_members(self, kind):
        return [a["member"] for a in self.cli("watch")["alerts"] if a["kind"] == kind]

    def control(self, name, action, version=0):
        request = fixture.panel.record_request(self.path, dict(member=name, action=action, text="",
                                                               version=version, nonce=uuid4().hex))
        self.cli("ack", name, str(request["id"]), "received")
        return request["id"]

    def test_chain_gates_each_report_and_routes_each_revision(self):
        self.pair()
        self.start("publisher")
        self.cli("link", "editor", "publisher", "final table")
        brief = self.cli("brief", "editor")
        self.assertEqual(brief["role"], "integrator")
        self.assertEqual(brief["keep_open_for"], ["handoff"])
        self.assertEqual(len(brief["handoffs"]), 2)
        self.denied("report", "editor", "no totals yet")
        self.denied("report", "publisher", "no table yet")

        result = self.cli("report", "author", "total = 12")
        number = result["report_id"]
        self.assertEqual(result["keep_open_for"], ["handoff"])
        self.denied("report", "editor", "ready but unused")
        incoming, = self.after_cursor("author")["handoffs"]
        self.assertEqual((incoming["need"], incoming["status"], incoming["event"]),
                         ("verified totals", "ready", number))
        outgoing, = self.after_cursor("publisher")["handoffs"]
        self.assertEqual((outgoing["status"], outgoing["event"]), ("waiting", None))
        self.assertCountEqual(self.after_cursor("editor")["handoffs"], [incoming, outgoing])
        watch = self.cli("watch")
        self.assertCountEqual(watch["handoffs"], [incoming, outgoing])
        self.assertEqual(fixture.panel.snapshot(self.path)["overview"], watch)
        self.assertEqual(self.alert_members("handoff"), ["editor"])

        self.cli("accept", "editor", "author", str(number), "row 3")
        self.assertEqual(self.cli("brief", "author")["keep_open_for"], [])
        table = self.cli("report", "editor", "table with row 3")
        self.assertEqual(table["keep_open_for"], ["handoff"])
        self.assertEqual(self.alert_members("handoff"), ["publisher"])
        self.denied("accept", "publisher", "editor", str(number), "wrong report")
        self.denied("report", "publisher", "skipped table")
        self.cli("accept", "publisher", "editor", str(table["report_id"]), "appendix")
        self.assertEqual(self.cli("report", "publisher", "published")["keep_open_for"], [])
        self.assertFalse(self.alert_members("handoff"))
        links = fixture.panel.snapshot(self.path)["overview"]["handoffs"]
        self.assertCountEqual([(h["author"], h["recipient"], h["status"], h["evidence"]) for h in links],
                              [("author", "editor", "accepted", "row 3"),
                               ("editor", "publisher", "accepted", "appendix")])
        for name in ("author", "editor", "publisher"):
            self.close(name)
        self.cli("finish", "published with both inputs")
        self.assertTrue(self.cli("watch")["finished"])

    def test_every_input_needs_its_own_acceptance(self):
        self.pair()
        self.start("rates")
        self.cli("link", "rates", "editor", "exchange rates")
        first = str(self.cli("report", "author", "totals")["report_id"])
        second = str(self.cli("report", "rates", "AUD per USD")["report_id"])
        self.assertTrue(self.cli("link", "author", "editor", "verified totals")["reused"])
        self.denied("link", "author", "editor", "different need")
        self.denied("accept", "editor", "rates", first, "other input")
        self.cli("accept", "editor", "author", first, "column A")
        self.denied("report", "editor", "one input missing")
        self.cli("accept", "editor", "rates", second, "column B")
        self.cli("report", "editor", "converted totals")
        self.cli("queue", "late", "additional data")
        self.denied("link", "late", "editor", "too late")

    def test_only_current_report_can_be_accepted_once_by_recipient(self):
        self.pair()
        self.start("other")
        self.assertNotIn("handoffs", self.cli("read", "other"))
        old = str(self.cli("report", "author", "draft")["report_id"])
        self.cli("revise", "author", "recalculate")
        self.denied("accept", "editor", "author", old, "withdrawn")
        self.assertIsNone(self.after_cursor("editor")["handoffs"][0]["event"])
        current = str(self.cli("report", "author", "corrected")["report_id"])
        notice = self.cli("read", "editor")["events"][-1]
        self.assertEqual(notice["kind"], "handoff")
        for wrong in (old, str(notice["id"]), str(notice["id"] + 100)):
            with self.subTest(number=wrong):
                self.denied("accept", "editor", "author", wrong, "invalid")
        self.denied("accept", "other", "author", current, "not linked")
        self.denied("accept", "author", "editor", current, "backwards")
        self.denied("accept", "editor", "author", "no number supplied")
        self.denied("accept", "editor", "author", current, "  ")
        self.denied("report", "editor", "no valid acceptance")
        self.cli("accept", "editor", "author", current, "corrected table")
        self.denied("accept", "editor", "author", current, "overwrite")
        self.assertEqual(self.cli("brief", "editor")["handoffs"][0]["evidence"], "corrected table")

    def test_fix_requires_author_repair_and_fresh_independent_approvals(self):
        self.pair()
        for name in ("check", "audit"):
            self.start(name, "--role", "verifier")
            self.cli("review", name, "author", "assign", "verify " + name)
        first = self.cli("report", "author", "draft")
        self.assertCountEqual(first["keep_open_for"], ["review", "handoff"])
        self.assertEqual(self.after_cursor("check")["checks"][0]["report"], first["report_id"])
        self.cli("review", "audit", "author", "pass", "units correct")
        fix = self.cli("review", "check", "author", "fix", "missing row")["id"]
        request, = self.after_cursor("author")["checks"]
        self.assertEqual((request["verifier"], request["status"], request["fix_event"]),
                         ("check", "fix", fix))
        self.assertEqual(self.cli("brief", "author")["checks"], [request])
        self.assertEqual(self.alert_members("fix"), ["author"])
        self.assertFalse(self.alert_members("handoff"))
        self.denied("accept", "editor", "author", str(first["report_id"]), "unapproved")
        self.denied("review", "check", "author", "pass", "no changes")
        self.denied("repair", "author")
        self.denied("repair", "author", str(first["report_id"]))
        self.denied("repair", "author", str(fix + 100))
        self.denied("repair", "check", str(fix))
        self.assertEqual(self.cli("repair", "author", str(fix))["state"], "reserved")
        self.denied("review", "check", "author", "pass", "no new report")
        self.assertIsNone(self.cli("brief", "check")["checks"][0]["report"])

        new = self.cli("report", "author", "added row")["report_id"]
        self.assertNotEqual(first["report_id"], new)
        self.denied("repair", "author", str(fix))
        self.denied("review", "author", "author", "pass", "self approval")
        self.denied("review", "editor", "author", "pass", "consumer approval")
        for name in ("check", "audit"):
            check, = self.after_cursor(name)["checks"]
            self.assertEqual((check["status"], check["report"]), ("pending", new))
        self.cli("review", "check", "author", "pass", "row present")
        self.denied("accept", "editor", "author", str(new), "only one pass")
        self.denied("report", "editor", "skip audit")
        self.assertEqual(self.cli("brief", "editor")["handoffs"][0]["status"], "waiting")
        before = self.cli("read", "editor")
        self.assertNotIn("handoff", [e["kind"] for e in before["events"]])
        self.cli("review", "audit", "author", "pass", "rechecked units")
        ready = self.cli("read", "editor", "--after", str(before["cursor"]))
        self.assertEqual([e["kind"] for e in ready["events"]], ["handoff"])
        self.assertEqual(ready["handoffs"][0]["event"], new)
        self.assertEqual(self.cli("brief", "author")["keep_open_for"], ["handoff"])
        self.denied("accept", "editor", "author", str(first["report_id"]), "superseded")
        self.cli("accept", "editor", "author", str(new), "included new row")
        self.cli("report", "editor", "integrated")

    def test_repair_id_belongs_to_one_author_and_one_revision(self):
        self.start("check", "--role", "verifier")
        fixes = {}
        for name in ("one", "two"):
            self.start(name)
            self.cli("review", "check", name, "assign", "check totals")
            self.cli("report", name, "draft")
            fixes[name] = self.cli("review", "check", name, "fix", "missing total")["id"]
        self.denied("repair", "two", str(fixes["one"]))
        self.cli("repair", "one", str(fixes["one"]))
        self.cli("report", "one", "updated totals")
        latest = self.cli("review", "check", "one", "fix", "rounding error")["id"]
        self.denied("repair", "one", str(fixes["one"]))
        self.assertEqual(self.cli("brief", "one")["checks"][0]["fix_event"], latest)
        self.cli("repair", "one", str(latest))
        self.cli("repair", "two", str(fixes["two"]))

    def test_late_review_withholds_ready_input_until_recheck(self):
        self.pair()
        self.start("check", "--role", "verifier")
        self.start("other", "--role", "verifier")
        report = self.cli("report", "author", "summary")["report_id"]
        self.assertEqual(self.alert_members("handoff"), ["editor"])
        self.cli("review", "check", "author", "assign", "check units")
        self.assertFalse(self.alert_members("handoff"))
        self.assertIsNone(self.after_cursor("editor")["handoffs"][0]["event"])
        self.denied("accept", "editor", "author", str(report), "held")
        self.denied("review", "other", "author", "pass", "not assigned")
        self.cli("review", "check", "author", "pass", "verified units")
        self.cli("accept", "editor", "author", str(report), "used summary")

    def test_accepted_revision_is_protected_across_all_consumers(self):
        self.pair()
        self.start("second")
        self.start("check", "--role", "verifier")
        self.start("audit", "--role", "verifier")
        self.cli("review", "audit", "author", "assign", "check totals")
        self.cli("link", "author", "second", "totals")
        report = str(self.cli("report", "author", "final")["report_id"])
        self.cli("review", "audit", "author", "pass", "totals match")
        self.cli("accept", "second", "author", report, "chart")
        before = self.cli("read", "all")
        reviews = self.cli("watch")["reviews"]
        self.denied("revise", "author", "change totals")
        self.denied("review", "check", "author", "assign", "retroactive review")
        self.denied("unlink", "author", "second", "erase acceptance")
        self.assertEqual(self.cli("read", "all"), before)
        self.assertEqual(self.cli("watch")["reviews"], reviews)
        self.assertEqual(self.cli("brief", "author")["state"], "reported")
        self.cli("accept", "editor", "author", report, "table")
        self.assertEqual(self.cli("brief", "author")["keep_open_for"], [])

    def test_pause_blocks_repair_review_and_accept_even_after_ack(self):
        self.pair()
        self.start("check", "--role", "verifier")
        self.cli("review", "check", "author", "assign", "recount")
        self.cli("report", "author", "v1")
        fix = self.cli("review", "check", "author", "fix", "count off")["id"]
        pause = self.control("author", "pause")
        self.denied("repair", "author", str(fix))
        brief = self.cli("brief", "author")
        self.assertCountEqual(brief["keep_open_for"], ["handoff", "review", "control"])
        self.assertEqual(brief["checks"][0]["fix_event"], fix)
        self.control("author", "resume", pause)
        self.cli("repair", "author", str(fix))
        number = str(self.cli("report", "author", "v2")["report_id"])

        pause = self.control("check", "pause")
        self.denied("review", "check", "author", "pass", "held")
        self.control("check", "resume", pause)
        self.cli("review", "check", "author", "pass", "count matches")
        pause = self.control("editor", "pause")
        self.denied("accept", "editor", "author", number, "held")
        self.assertFalse(self.alert_members("handoff"))
        self.control("editor", "resume", pause)
        self.assertEqual(self.alert_members("handoff"), ["editor"])
        self.cli("pulse", "editor", "quota", "out of capacity")
        self.denied("accept", "editor", "author", number, "quota")
        self.assertFalse(self.alert_members("handoff"))
        self.cli("recover", "editor", "retry", "capacity restored", "--thread", "thread-editor")
        self.cli("accept", "editor", "author", number, "revised table")

    def test_one_slot_preserves_report_for_queued_recipient(self):
        self.cli("configure", "--slots", "1")
        self.start("author")
        self.cli("queue", "editor", "assemble table", "--role", "integrator")
        self.cli("link", "author", "editor", "totals")
        number = self.cli("report", "author", "total = 10")["report_id"]
        self.assertEqual(self.cli("brief", "editor")["state"], "queued")
        self.denied("accept", "editor", "author", str(number), "queued")
        self.denied("reserve", "editor", "--effort", "high")
        self.close("author")
        self.cli("reserve", "editor", "--effort", "high")
        self.denied("accept", "editor", "author", str(number), "unbound")
        self.cli("bind", "editor", "thread-editor")
        ready, = self.after_cursor("editor")["handoffs"]
        self.assertEqual((ready["status"], ready["event"]), ("ready", number))
        self.cli("accept", "editor", "author", str(number), "row 4")
        self.cli("report", "editor", "integrated")
        self.close("editor")
        self.cli("finish", "done in one slot")

    def test_interrupted_author_needs_explicit_release_and_replacement(self):
        self.pair()
        self.close("author")
        self.assertEqual(self.alert_members("handoff"), ["lead"])
        self.start("replacement")
        number = str(self.cli("report", "replacement", "recovered totals")["report_id"])
        self.close("replacement")
        self.cli("link", "replacement", "editor", "recovered totals")
        self.cli("accept", "editor", "replacement", number, "used recovery")
        self.denied("report", "editor", "original link still open")
        self.cli("unlink", "author", "editor", "author interrupted, replacement checked")
        self.assertFalse(self.alert_members("handoff"))
        self.cli("report", "editor", "used replacement")
        self.close("editor")
        self.cli("finish", "recovered")

    def test_interrupted_recipient_blocks_finish_until_unlinked(self):
        self.pair()
        number = str(self.cli("report", "author", "ready")["report_id"])
        self.close("author")
        self.control("editor", "stop")
        self.denied("accept", "editor", "author", number, "stopped")
        self.close("editor")
        self.assertEqual(self.alert_members("handoff"), ["lead"])
        self.denied("accept", "editor", "author", number, "already closed")
        self.denied("finish", "orphaned input")
        self.assertFalse(fixture.panel.snapshot(self.path)["overview"]["finished"])
        self.cli("unlink", "author", "editor", "lead integrated after interruption")
        self.assertEqual(self.cli("watch")["handoffs"], [])
        self.cli("finish", "resolved explicitly")

    def test_dependency_cycles_and_verifier_links_roll_back(self):
        self.start("one")
        self.start("two")
        self.cli("queue", "three", "assemble findings")
        self.start("check", "--role", "verifier")
        self.cli("link", "one", "two", "observations")
        self.cli("link", "two", "three", "findings")
        before = self.cli("read", "all")
        self.denied("link", "one", "one", "self")
        self.denied("link", "three", "one", "indirect loop")
        self.denied("link", "check", "one", "review as input")
        self.denied("link", "one", "check", "bypass review")
        self.denied("team", "three", "--role", "verifier")
        self.assertEqual(self.cli("read", "all"), before)
        self.assertEqual(self.cli("brief", "three")["role"], "worker")
        self.cli("report", "one", "observations ready")

    def test_captain_dependencies_apply_to_link_and_reparenting(self):
        self.start("captain", "--role", "captain")
        self.start("helper", "--parent", "captain")
        self.cli("queue", "relay", "publish summary")
        self.cli("link", "captain", "relay", "summary")
        self.denied("link", "relay", "helper", "cycle through captain")
        self.denied("team", "relay", "--parent", "captain")
        self.assertEqual(self.cli("brief", "relay")["owner"], "lead")
        brief = self.cli("brief", "captain")
        self.assertEqual(brief["helpers"], ["helper"])
        self.assertCountEqual(brief["keep_open_for"], ["helpers", "handoff"])
        self.cli("link", "helper", "captain", "details")
        number = self.cli("report", "helper", "evidence")["report_id"]
        self.cli("accept", "captain", "helper", str(number), "in summary")
        self.denied("report", "captain", "helper still open")
        self.close("helper")
        self.assertEqual(self.cli("brief", "captain")["helpers"], [])
        self.cli("report", "captain", "summary ready")
        self.assertEqual(self.alert_members("handoff"), ["relay"])

    def test_legacy_reads_and_panel_do_not_migrate_board(self):
        self.cli("queue", "worker", "original assignment")
        with closing(sqlite3.connect(self.path)) as db:
            with db:
                for table in ("crew", "channels", "areas", "subscriptions", "reviews", "completion",
                              "recovery", "handoffs"):
                    db.execute("DROP TABLE IF EXISTS " + table)
            # Keep this connection open so SQLite can detect commits from any reader.
            version = db.execute("PRAGMA data_version").fetchone()
            schema = db.execute("PRAGMA schema_version").fetchone()
            brief = self.cli("brief", "worker")
            self.assertEqual((brief["owner"], brief["role"], brief["outcome"]),
                             ("lead", "worker", "original assignment"))
            self.assertEqual(brief["keep_open_for"], [])
            self.assertEqual(brief["helpers"], [])
            for view in (brief, self.after_cursor("worker"), self.after_cursor("lead")):
                self.assertFalse(view.get("checks"))
                self.assertFalse(view.get("handoffs"))
            watch = self.cli("watch")
            self.assertEqual(watch["handoffs"], [])
            self.assertEqual(fixture.panel.snapshot(self.path)["overview"], watch)
            self.assertEqual(db.execute("PRAGMA schema_version").fetchone(), schema)
            self.assertEqual(db.execute("PRAGMA data_version").fetchone(), version)
