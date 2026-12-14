"""Black-box Swarm start checks with disposable boards and direct loopback HTTP."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest


BOARD = Path(os.getenv("SWARM_TEST_SCRIPT", Path(__file__).resolve().parents[1] / "swarm/scripts/board.py")).resolve()
PANEL = BOARD.with_name("panel.py")
HOST = "127.0.0.1"
DEFAULTS = ("quality", "selected", None)


class StartTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="swarm start ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "Bản nháp"
        self.project.mkdir()
        self.state = self.root / "state"
        self.env = {**os.environ, "SWARM_STATE_DIR": str(self.state), "PYTHONUTF8": "1"}
        self.goal = f"Rà soát {self.root.name}"
        self.other_goal = f"Draft {self.root.name}"
        self.viewers = {}
        self.viewer_lock = threading.Lock()

    def cli(self, *args, script=BOARD, cwd=None, fails=False):
        result = subprocess.run(
            [sys.executable, "-B", script, *args], cwd=cwd or self.project, env=self.env,
            capture_output=True, encoding="utf-8", timeout=15,
        )
        # Never include command output or a viewer URL in failure messages.
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            error = re.search(r"^([A-Za-z]+Error):", result.stderr, re.MULTILINE)
            reason = f", {error[1]}" if error else ""
            raise self.failureException(
                f"{script.name} did not return JSON (exit {result.returncode}{reason})"
            ) from None
        info = data.get("panel") or data
        if "pid" in info:
            self.track_viewer(info)
        self.assertEqual(result.returncode, 1 if fails else 0)
        self.assertFalse(bool(result.stderr), f"{script.name} wrote to stderr")
        self.assertEqual(len(result.stdout.splitlines()), 1)
        if "board" in data:
            path = Path(data["board"])
            self.assertTrue(path.is_absolute() and path.resolve(strict=True).is_relative_to(self.state))
            self.assertTrue(path.is_file())
        return data

    def track_viewer(self, info):
        pid = info["pid"]
        self.assertTrue(type(pid) is int and pid > 1 and pid not in (os.getpid(), os.getppid()))
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})(/[A-Za-z0-9_-]+/)", info["url"])
        self.assertTrue(bool(match), "Expected a private HTTP viewer on IPv4 loopback")
        port, prefix = int(match[1]), match[2]
        self.assertLessEqual(port, 65535)
        with self.viewer_lock:
            if pid not in self.viewers:
                self.viewers[pid] = (port, prefix)
                self.addCleanup(self.stop_viewer, pid)
        self.assertGreaterEqual(len(prefix.strip("/")), 32)

    def snapshot(self, pid):
        port, prefix = self.viewers[pid]
        with closing(HTTPConnection(HOST, port, timeout=3)) as connection:
            connection.request("GET", prefix + "state")
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            return json.loads(response.read())

    def stop_viewer(self, pid):
        if pid not in self.viewers:
            return  # Already stopped explicitly in the restart test.
        port, _ = self.viewers[pid]
        try:
            # Only signal a live viewer serving one of this test's unique goals.
            goal = self.snapshot(pid)["goal"]
            self.assertIn(goal, (self.goal, self.other_goal))
            os.kill(pid, signal.SIGTERM)
        except (ConnectionRefusedError, ProcessLookupError):
            pass
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with socket.socket() as sock:
                sock.settimeout(0.1)
                if sock.connect_ex((HOST, port)) != 0:
                    del self.viewers[pid]
                    return
            time.sleep(0.02)
        self.fail("Test viewer did not stop")

    def check_settings(self, data, settings):
        self.assertEqual((data["mode"], data["lead"], data["slots"]), settings)

    def check_start(self, data, *, board=None, goal=None, settings=DEFAULTS, reused=False):
        if board is not None:
            self.assertEqual(data["board"], board)
        self.check_settings(data, settings)
        info = data["panel"]
        self.assertTrue(isinstance(info, dict), "Expected start to return a viewer")
        self.assertEqual(set(info), {"pid", "url", "reused"})
        self.assertIs(type(info["reused"]), bool)
        if reused is not None:
            self.assertIs(info["reused"], reused)
        state = self.snapshot(info["pid"])
        self.assertEqual(state["goal"], goal or self.goal)
        self.check_settings(state, settings)
        return info

    def check_same_viewer(self, first, second):
        self.assertEqual(first["pid"], second["pid"])
        self.assertTrue(first["url"] == second["url"], "Expected the same viewer URL")

    def test_default_start_shows_live_board(self):
        created = self.cli("start", "--goal", self.goal)
        first = self.check_start(created)
        board = created["board"]
        self.check_settings(self.cli("--board", board, "status"), DEFAULTS)
        self.cli("--board", board, "queue", "draft", "Read draft")
        self.assertEqual([t["name"] for t in self.snapshot(first["pid"])["tasks"]], ["draft"])

    def test_resume_retains_current_settings(self):
        created = self.cli("start", "--goal", self.goal)
        first = self.check_start(created)
        board = created["board"]
        settings = ("balanced", "persistent", 4)
        self.cli("--board", board, "configure", "--mode", "balanced",
                 "--lead", "persistent", "--slots", "4")
        resumed = self.cli("--board", board, "start")
        second = self.check_start(resumed, board=board, settings=settings, reused=True)
        self.check_same_viewer(first, second)

    def test_nondefault_start_and_separate_boards(self):
        one = self.cli("start", "--goal", self.goal, "--mode", "ultra",
                       "--lead", "persistent", "--slots", "3")
        settings = ("ultra", "persistent", 3)
        first = self.check_start(one, settings=settings)
        two = self.cli("start", "--goal", self.other_goal)
        second = self.check_start(two, goal=self.other_goal)
        self.assertNotEqual(one["board"], two["board"])
        self.assertTrue(first["url"] != second["url"], "Separate boards shared a viewer URL")
        resumed = self.cli("--board", one["board"], "start")
        again = self.check_start(resumed, board=one["board"], settings=settings, reused=True)
        self.check_same_viewer(first, again)
        self.assertEqual(self.snapshot(second["pid"])["goal"], self.other_goal)

    def test_concurrent_starts_on_headless_new_board(self):
        new = self.cli("new", "--goal", self.goal)
        self.assertTrue(new.get("panel") is None)
        board = new["board"]
        ready = threading.Barrier(2, timeout=5)

        def start():
            ready.wait()
            return self.cli("--board", board, "start")

        # Both calls register their own cleanup even if the other call fails.
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(start) for _ in range(2)]
        panels = [self.check_start(f.result(), board=board, reused=None) for f in futures]
        self.check_same_viewer(*panels)
        self.assertCountEqual([panel["reused"] for panel in panels], [False, True])

    def test_panel_cli_and_start_share_one_viewer(self):
        board = self.cli("new", "--goal", self.goal)["board"]
        first = self.cli("--board", board, script=PANEL)
        self.assertEqual(set(first), {"url", "pid"})
        resumed = self.cli("--board", board, "start")
        self.check_same_viewer(first, self.check_start(resumed, board=board, reused=True))
        again = self.cli("--board", board, script=PANEL)
        self.assertEqual(set(again), {"url", "pid"})
        self.check_same_viewer(first, again)

    def test_no_panel_on_create_and_resume(self):
        created = self.cli("start", "--goal", self.goal, "--mode", "ultra", "--no-panel")
        board = created["board"]
        settings = ("ultra", "selected", None)
        for data in (created, self.cli("--board", board, "start", "--no-panel")):
            self.assertTrue(data["panel"] is None, "Headless start returned a viewer")
            self.assertEqual(data["board"], board)
            self.check_settings(data, settings)
        # Null output alone would miss a viewer silently launched in the background.
        first = self.cli("--board", board, "start")
        self.check_start(first, board=board, settings=settings, reused=False)

    def test_stale_viewer_is_restarted(self):
        created = self.cli("start", "--goal", self.goal)
        board = created["board"]
        self.stop_viewer(self.check_start(created)["pid"])
        restarted = self.cli("--board", board, "start")
        fresh = self.check_start(restarted, board=board, reused=False)
        resumed = self.cli("--board", board, "start")
        self.check_same_viewer(fresh, self.check_start(resumed, board=board, reused=True))

    def test_wrong_project_cannot_reuse_live_viewer(self):
        created = self.cli("start", "--goal", self.goal)
        first = self.check_start(created)
        board = created["board"]
        error = self.cli("--board", board, "start", cwd=self.root, fails=True)
        self.assertEqual(set(error), {"error"})
        self.assertTrue(bool(error["error"]))
        self.assertEqual(self.snapshot(first["pid"])["goal"], self.goal)


if __name__ == "__main__":
    unittest.main()
