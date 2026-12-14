"""Black-box panel controls on disposable local boards."""

from contextlib import closing
from http.client import HTTPConnection
import json
import secrets
import unittest

if __package__:
    from . import test_panel
else:
    import test_panel


class ControlTest(unittest.TestCase):
    # Share the fixture and its registered cleanups without collecting PanelTest.
    cli = test_panel.PanelTest.cli
    command = test_panel.PanelTest.command
    stop_panel = test_panel.PanelTest.stop_panel
    start = test_panel.PanelTest.start
    request = test_panel.PanelTest.request
    state = test_panel.PanelTest.state

    def setUp(self):
        test_panel.PanelTest.setUp(self)
        self.worker("worker")
        self.start()

    def worker(self, name):
        self.command("queue", name, "Check draft for " + name)
        self.command("reserve", name, "--effort", "high", "--basis", "Draft review")
        self.command("bind", name, "dummy-" + name)

    def payload(self, action, text="", *, member="worker", version=0):
        return {"member": member, "action": action, "text": text,
                "nonce": secrets.token_hex(16), "version": version}

    def post(self, payload, *, status=200, headers=None, path=None):
        fields = {"Origin": f"http://127.0.0.1:{self.url.port}",
                  "Content-Type": "application/json", "X-Swarm": "panel"}
        fields.update(headers or {})
        before = self.state() if status != 200 else None
        with closing(HTTPConnection(test_panel.HOST, self.url.port, timeout=3)) as conn:
            conn.request("POST", path or self.url.path + "control", json.dumps(payload),
                         {k: v for k, v in fields.items() if v is not None})
            response = conn.getresponse()
            body = response.read()
            if status == '4xx':
                self.assertIn(response.status, range(400, 500))
            else:
                self.assertEqual(response.status, status)
        if before is not None:
            self.assertEqual(self.state(), before)
            return
        data = json.loads(body)
        self.assertEqual(data["status"], "pending")
        return data["id"]

    def reject(self, *args):
        before = self.state()
        self.cli(test_panel.BOARD, "--board", self.board, *args, fails=True)
        self.assertEqual(self.state(), before)

    def check_control(self, payload, cid, *, reader=None, reply=None):
        views = [self.state(), self.command("status")]
        if reader:
            views.append(self.command("read", reader))
        for view in views:
            matches = [c for c in view["controls"] if c["id"] == cid]
            self.assertEqual(len(matches), 1)
            entry = matches[0]
            for key in ("member", "action", "text"):
                self.assertEqual(entry[key], payload[key])
            self.assertIn("reply", entry)
            self.assertEqual(entry["status"], "pending" if reply is None else "acknowledged")
            if reply is not None:
                self.assertEqual(entry["reply"], reply)

    def test_message_retry_routing_and_ack(self):
        self.worker("another")
        payload = self.payload("message", "Kiểm tra bản nháp")
        cid = self.post(payload)
        before = self.state()
        self.assertEqual(self.post(payload), cid)
        self.assertEqual(self.state(), before)
        self.assertEqual(len(before["controls"]), 1)
        self.check_control(payload, cid, reader="worker")
        other = self.command("read", "another")
        self.assertFalse(other.get("controls"))
        self.assertNotIn(payload["text"], json.dumps(other, ensure_ascii=False))
        self.reject("ack", "another", str(cid), "Wrong target")
        self.command("ack", "worker", str(cid), "Đã đọc")
        self.check_control(payload, cid, reply="Đã đọc")

    def test_version_is_per_member(self):
        self.worker("another")
        cid = self.post(self.payload("message", "First"))
        self.post(self.payload("message", "Stale"), status=409)
        self.post(self.payload("message", "Independent", member="another"))
        self.post(self.payload("message", "Next", version=cid))

    def test_origin_and_panel_header(self):
        for headers in ({"Origin": None}, {"Origin": f"http://localhost:{self.url.port}"},
                        {"X-Swarm": "other"}):
            with self.subTest(headers=headers):
                self.post(self.payload("message", "Check"), status=403, headers=headers)

    def test_validation(self):
        self.post(self.payload("message", "Check", member="missing"), status=409)
        self.post(self.payload("resume"), status=409)
        for changes in ({"nonce": "a" * 31}, {"nonce": "A" * 32}, {"nonce": "g" * 32},
                        {"text": ""}, {"text": "x" * 2001}, {"action": "pause"},
                        {"action": "stop"}, {"action": "unknown"}):
            with self.subTest(fields=list(changes), size=len(changes.get("text", ""))):
                self.post(self.payload("message", "x") | changes, status='4xx')
        self.post(self.payload("message", "x" * 2000))

    def test_pause_blocks_reports_until_resume(self):
        pause = self.post(self.payload("pause"))
        self.reject("report", "worker", "Before ack")
        self.command("ack", "worker", str(pause), "Paused")
        self.reject("report", "worker", "Still paused")
        self.post(self.payload("resume", "extra", version=pause), status='4xx')
        resume = self.post(self.payload("resume", version=pause))
        self.command("ack", "worker", str(resume), "Resumed")
        self.command("report", "worker", "Done")

    def test_pending_survives_cursor_and_cannot_be_spoofed_by_post(self):
        self.command("post", "lead", "worker", "pause")
        self.assertFalse(self.command("read", "worker").get("controls"))
        cid = self.post(self.payload("message", "Confirm this before you finish"))
        read = self.command("read", "worker", "--after", str(cid))
        self.assertEqual(read["events"], [])
        self.assertEqual(read["controls"][0]["id"], cid)
        self.reject("report", "worker", "Too soon")
        self.command("ack", "worker", str(cid), "Confirmed")
        self.reject("ack", "worker", str(cid), "Repeated")
        self.command("report", "worker", "Ready")

    def test_late_message_is_forwarded_once(self):
        self.command("report", "worker", "Already returned")
        cid = self.post(self.payload("message", "One more question"))
        self.command("close", "worker", "dummy-worker", "Worker ended")
        item = self.command("read", "lead", "--after", str(cid))["controls"][0]
        self.assertEqual((item["id"], item["status"], item["recipient"]), (cid, "forwarded", "lead"))
        self.reject("ack", "worker", str(cid), "Wrong recipient")
        self.command("ack", "lead", str(cid), "I will handle it")
        self.assertFalse(self.command("read", "all").get("controls"))

    def test_lead_and_superseded_pause(self):
        note = self.post(self.payload("message", "Reconsider this", member="lead"))
        self.command("ack", "lead", str(note), "Received")
        pause = self.post(self.payload("pause"))
        resume = self.post(self.payload("resume", version=pause))
        self.reject("ack", "worker", str(pause), "Out of date")
        self.command("ack", "worker", str(resume), "Continuing")
        self.assertFalse(self.command("read", "all").get("controls"))
        self.command("report", "worker", "Done")

    def test_stop_needs_confirmed_close(self):
        payload = self.payload("stop")
        cid = self.post(payload)
        self.assertEqual(self.command("status")["occupied"], 1)
        self.reject("close", "worker", "dummy-wrong", "Unconfirmed")
        self.check_control(payload, cid, reader="worker")
        self.assertEqual(self.state()["occupied"], 1)
        self.command("close", "worker", "dummy-worker", "Confirmed")
        state = self.state()
        self.assertEqual(state["occupied"], 0)
        self.assertFalse(any(c["id"] == cid and c["status"] == "pending"
                             for c in state.get("controls", [])))

    def test_closed_followup_goes_to_lead(self):
        self.command("report", "worker", "Done")
        self.command("close", "worker", "dummy-worker", "Verified")
        closed = self.state()["tasks"][0]["state"]
        self.post(self.payload("message", "Another check"), status=409)
        for text in ("", "x" * 2001):
            self.post(self.payload("followup", text), status='4xx')
        payload = self.payload("followup", "?")
        cid = self.post(payload)
        self.check_control(payload, cid, reader="lead")
        self.command("ack", "lead", str(cid), "Handled")
        self.check_control(payload, cid, reply="Handled")
        state = self.state()
        self.assertEqual(state["occupied"], 0)
        self.assertEqual(state["tasks"][0]["state"], closed)

    def test_isolated_panels(self):
        first = self.url
        self.board = self.cli(test_panel.BOARD, "new", "--goal", "Second", "--mode", "ultra",
                              "--lead", "persistent")["board"]
        self.worker("worker")
        self.start()
        second = self.url
        self.assertNotEqual(first.path, second.path)
        payload = self.payload("message", "Only first")
        self.post(payload, path=first.path + "control", status='4xx')
        before = self.state()
        self.url = first
        self.assertFalse(self.state().get("controls"))
        cid = self.post(payload)
        self.assertEqual(self.state()["controls"][0]["id"], cid)
        self.url = second
        self.assertEqual(self.state(), before)
        self.assertFalse(self.command("status").get("controls"))


if __name__ == "__main__":
    unittest.main()
