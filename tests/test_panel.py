"""Black-box panel checks using disposable boards and direct loopback connections."""

from contextlib import closing
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.parse import urlsplit


BOARD = Path(os.getenv("SWARM_TEST_SCRIPT", Path(__file__).resolve().parents[1] / "swarm/scripts/board.py")).resolve()
PANEL = BOARD.with_name("panel.py")
HOST = "127.0.0.1"


class PanelTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="swarm panel ")
        self.addCleanup(temp.cleanup)
        self.launched = set()
        self.root = Path(temp.name).resolve()
        self.project = self.root / "Bản nháp"
        self.project.mkdir()
        self.env = {**os.environ, "SWARM_STATE_DIR": str(self.root / "state"), "PYTHONUTF8": "1"}
        new = self.cli(BOARD, "new", "--goal", "Rà soát", "--mode", "ultra", "--lead", "persistent")
        self.board = new["board"]
        self.assertTrue(Path(self.board).resolve(strict=True).is_relative_to(self.root / "state"))

    def cli(self, script, *args, cwd=None, fails=False):
        result = subprocess.run([sys.executable, "-B", script, *args], cwd=cwd or self.project,
                                env=self.env, capture_output=True, encoding="utf-8", timeout=10)
        data = json.loads(result.stdout)
        viewer = data.get("panel") or data
        if "pid" in viewer and viewer["pid"] not in self.launched:
            pid = viewer["pid"]
            self.assertTrue(type(pid) is int and pid > 1 and pid != os.getpid())
            self.launched.add(pid)
            self.addCleanup(self.stop_panel, pid, urlsplit(viewer["url"]).port)
        self.assertEqual(result.returncode, 1 if fails else 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(len(result.stdout.splitlines()), 1)
        return data

    def command(self, *args):
        return self.cli(BOARD, "--board", self.board, *args)

    def stop_panel(self, pid, port):
        # Only the PID returned by this test's launch. No shutdown route or process search.
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            with socket.socket() as sock:
                sock.settimeout(0.1)
                if sock.connect_ex((HOST, port)) != 0:
                    return
            time.sleep(0.02)
        self.fail("Test panel did not stop")

    def start(self, preview=False):
        extra = ["--preview"] if preview else []
        info = self.cli(PANEL, "--board", self.board, *extra)
        self.assertEqual(set(info), {"url", "pid"})
        self.url = urlsplit(info["url"])
        self.assertEqual((self.url.scheme, self.url.hostname), ("http", HOST))
        self.assertTrue(self.url.port)
        self.assertEqual(self.url.fragment, "demo" if preview else "")
        self.assertEqual(self.url.query, "")
        self.assertTrue(len(self.url.path.strip("/")) >= 32 and self.url.path.endswith("/"))

    def request(self, name="state", *, absolute=False, method="GET", headers=None, status=200):
        path = name if absolute else self.url.path + name
        with closing(HTTPConnection(HOST, self.url.port, timeout=3)) as conn:
            conn.request(method, path, headers=headers or {})
            response = conn.getresponse()
            body = response.read()
            self.assertEqual(response.status, status)
            self.assertNotIn("Server", response.headers)
            self.assertNotIn("Access-Control-Allow-Origin", response.headers)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
            self.assertEqual(response.getheader("Referrer-Policy"), "no-referrer")
            policy = response.getheader("Content-Security-Policy").split("; ")
            self.assertIn("script-src 'self'", policy)
            self.assertIn("style-src 'self' 'unsafe-inline'", policy)
            return body, response.headers.get_content_type()

    def state(self):
        body, content_type = self.request()
        self.assertEqual(content_type, "application/json")
        return json.loads(body)

    def test_live_snapshot(self):
        self.start()
        first = self.state()
        overview = first.pop("overview")
        self.assertEqual(overview["members"], {})
        self.assertFalse(overview["finished"])
        self.assertEqual(first, {
            "goal": "Rà soát", "mode": "ultra", "lead": "persistent", "slots": None,
            "occupied": 0, "tasks": [], "events": [], "sources": [], "cursor": 0,
        })
        self.command("queue", "edit", "Check draft", "--write", "docs/draft", "--scope", "Draft")
        self.command("reserve", "edit", "--effort", "high", "--basis", "private basis")
        self.assertIs(self.state()["tasks"][0]["bound"], False)
        self.command("bind", "edit", "private-thread-id")
        self.command("report", "edit", "Xong")
        self.command("post", "lead", "all", "Review")
        second = self.state()
        overview = second.pop("overview")
        self.assertEqual(overview["members"]["edit"]["phase"], "reported")
        self.assertNotIn("private-thread-id", json.dumps(overview))
        self.assertEqual(second, {
            "goal": "Rà soát", "mode": "ultra", "lead": "persistent", "slots": None,
            "occupied": 1, "cursor": 2, "sources": [],
            "tasks": [{"name": "edit", "brief": "Check draft", "writes": ["docs/draft"],
                       "state": "reported", "reason": None, "requested_effort": "high",
                       "scope": "draft", "mode_at_reservation": "ultra", "bound": True}],
            "events": [{"id": 1, "kind": "report", "sender": "edit", "recipient": "lead", "text": "Xong"},
                       {"id": 2, "kind": "post", "sender": "lead", "recipient": "all", "text": "Review"}],
        })
        self.command("close", "edit", "private-thread-id", "Verified")
        state = self.state()
        self.assertEqual(state["occupied"], 0)
        self.assertEqual(state["tasks"][0]["reason"], "Verified")
        self.assertIs(state["tasks"][0]["bound"], True)

    def test_shared_sources_and_legacy_board(self):
        self.start()
        self.command("source", "lead", "first")
        self.command("wave", "--member", "reader", "medium", "draft", "Read draft")
        self.command("source", "reader", "second")
        self.command("source", "lead", "first", "--finding", "Đã đọc")
        self.assertEqual(self.state()["sources"], [
            {"ref": "second", "owner": "reader", "finding": None},
            {"ref": "first", "owner": "lead", "finding": "Đã đọc"},
        ])
        # Simulate a board predating source claims in this disposable fixture.
        with closing(sqlite3.connect(self.board)) as db, db:
            db.execute("DROP TABLE sources")
        self.assertEqual(self.state()["sources"], [])

    def test_preview_and_allowlist(self):
        self.start(preview=True)
        self.assertEqual(self.state()["goal"], "Rà soát")
        icon = PANEL.parents[1] / "assets/swarm.png"
        self.assertEqual(self.request("swarm.png"), (icon.read_bytes(), "image/png"))
        for name, mime in [("", "text/html"), ("index.html", "text/html"), ("pixel.css", "text/css"),
                           ("pixel.js", "text/javascript"), ("art.js", "text/javascript"),
                           ("pixel.woff2", "font/woff2")]:
            asset = PANEL.parents[1] / "panel" / (name or "index.html")
            self.assertTrue(asset.is_file(), name)
            self.assertEqual(self.request(name), (asset.read_bytes(), mime))
        for path in ["/", "/state", "/wrong/state", "/" + self.url.path + "state"]:
            self.request(path, absolute=True, status=404)
        for path in ["../scripts/board.py", "%2e%2e/scripts/panel.py", "state?path=x", "shutdown"]:
            self.request(path, status=404)
        for host in ["localhost", "127.0.0.1", "invalid.example"]:
            self.request(headers={"Host": host}, status=403)
        for method in ["POST", "DELETE", "OPTIONS"]:
            self.request(method=method, status=405)

    def test_origin_and_read_only(self):
        self.cli(PANEL, "--board", "relative.db", fails=True)
        self.cli(PANEL, "--board", self.board, cwd=self.root, fails=True)
        with closing(sqlite3.connect(self.board)) as db:
            version = db.execute("PRAGMA data_version").fetchone()
            self.start()
            self.state()
            self.assertEqual(db.execute("PRAGMA data_version").fetchone(), version)
            db.execute("UPDATE board SET project='other'")
            self.assertEqual(self.state()["goal"], "Rà soát")  # Uncommitted change is invisible.
            db.commit()
        self.assertEqual(self.request(status=503)[0], b"")
        error = self.cli(PANEL, "--board", self.board, fails=True)
        self.assertEqual(set(error), {"error"})

    def test_moved_skill_and_missing_panel_leave_same_board_usable(self):
        # Simulate a skill upgrade without changing either installed runtime.
        copied = self.root / "Fresh path" / "swarm"
        scripts = copied / "scripts"
        scripts.mkdir(parents=True)
        for script in ("board.py", "work_claims.py", "panel.py", "controls.py", "coordination.py", "workspace.py", "research.py", "peer_questions.py", "handoffs.py"):
            shutil.copy2(BOARD.parent / script, scripts / script)
        new = self.cli(scripts / "board.py", "start", "--goal", "Recoverable")
        self.assertIsNone(new["panel"])
        self.assertTrue(new["panel_error"])
        self.assertNotIn("url", new)
        self.cli(BOARD, "--board", new["board"], "queue", "work", "Read only")
        shutil.copytree(PANEL.parents[1] / "panel", copied / "panel")
        viewer = self.cli(scripts / "panel.py", "--board", new["board"])
        self.url = urlsplit(viewer["url"])
        self.assertEqual([t["name"] for t in self.state()["tasks"]], ["work"])
        self.assertEqual(self.state()["goal"], "Recoverable")
        self.assertEqual(self.request("index.html")[1], "text/html")

    def test_stale_registry_cannot_redirect_to_another_board(self):
        self.start()
        first = self.url
        second = self.cli(BOARD, "new", "--goal", "Other local run")["board"]
        shutil.copyfile(Path(self.board).with_suffix(".viewer"), Path(second).with_suffix(".viewer"))
        self.url = urlsplit(self.cli(PANEL, "--board", second)["url"])
        self.assertNotEqual(first.port, self.url.port)
        self.assertEqual(self.state()["goal"], "Other local run")
        self.url = first
        self.assertEqual(self.state()["goal"], "Rà soát")


if __name__ == "__main__":
    unittest.main()
