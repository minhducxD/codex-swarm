"""Exercise adaptive capacity, assignment and source claims through the CLI without model calls."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(os.getenv("SWARM_TEST_SCRIPT", Path(__file__).resolve().parents[1] / "swarm/scripts/board.py")).resolve()


class UltraTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="swarm ultra ")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.project = root / "project"
        self.project.mkdir()
        self.env = {**os.environ, "SWARM_STATE_DIR": str(root / "state"), "PYTHONUTF8": "1"}

    def cli(self, *args, error=None):
        prefix = [] if args[0] == "new" else ["--board", self.board]
        result = subprocess.run(
            [sys.executable, "-B", SCRIPT, *prefix, *args], cwd=self.project,
            env=self.env, capture_output=True, encoding="utf-8", timeout=12,
        )
        self.assertEqual(result.returncode, 1 if error else 0, (args, result.stdout, result.stderr))
        data = json.loads(result.stdout)
        if error:
            self.assertIn(error, data["error"])
        elif args[0] == "new":
            self.board = data["board"]
        return data

    def settings(self, data, mode, slots, lead="selected"):
        self.assertEqual((data["mode"], data["slots"], data["lead"]), (mode, slots, lead))

    def reserve(self, name, error=None):
        data = self.cli("reserve", name, "--effort", "medium", error=error)
        if not error:
            self.assertEqual(data["spawn_args"]["reasoning_effort"], "medium")

    def test_concurrent_readers(self):
        new = self.cli("new", "--goal", "Review sources", "--mode", "ultra", "--lead", "persistent")
        self.settings(new, "ultra", None, "persistent")
        names = [f"research{i}" for i in range(1, 6)] + ["review", "audit"]
        for name in names:
            self.cli("queue", name, f"Check source for {name}")
        with ThreadPoolExecutor(max_workers=len(names)) as pool:
            list(pool.map(self.reserve, names))
        status = self.cli("status")
        self.settings(status, "ultra", None, "persistent")
        self.assertEqual(status["occupied"], len(names))
        self.assertCountEqual([task["name"] for task in status["tasks"]], names)
        for task in status["tasks"]:
            self.assertEqual((task["state"], task["writes"], task["requested_effort"]),
                             ("reserved", [], "medium"))

    def test_market_wave_reuses_assigned_and_completed_work(self):
        self.cli("new", "--mode", "ultra", "--lead", "persistent", "--goal", "Research content")
        members = [
            ("audience", "high", "comments", "Extract unmet needs from comments"),
            ("creators", "medium", "channels", "Find comparable creators"),
            ("formats", "xhigh", "openings", "Compare opening shots"),
            ("demand", "high", "trends", "Measure changes in search demand"),
            ("gaps", "max", "counterexamples", "Find failures of common content advice"),
            ("clone", "max", "  COMMENTS ", "Study viewer requests in the comment section"),
            ("copy", "high", "other", "Find   comparable CREATORS!"),
        ]
        args = ["wave"]
        for item in members:
            args.extend(("--member", *item))
        first = self.cli(*args)
        self.assertEqual([t["name"] for t in first["reservations"]], [m[0] for m in members[:5]])
        self.assertEqual([t["spawn_args"]["reasoning_effort"] for t in first["reservations"]],
                         [m[1] for m in members[:5]])
        self.assertTrue(all(t["lead_at_reservation"] == "persistent" and not t["writes"]
                            for t in first["reservations"]))
        self.assertEqual([(r["owner"], r["match"]) for r in first["reused"]],
                         [("audience", "scope"), ("creators", "brief")])
        status = self.cli("status", "--member", "gaps")
        self.assertEqual(status["occupied"], 5)
        self.assertEqual([t["name"] for t in status["tasks"]], ["gaps"])
        self.cli("bind", "audience", "thread1")
        self.cli("report", "audience", "Confirmed one unmet need")
        self.cli("close", "audience", "thread1", "Evidence accepted")
        retry = self.cli(*args)
        self.assertEqual(retry["reservations"], [])
        self.assertEqual(len(retry["reused"]), 7)
        self.assertEqual(retry["reused"][0]["state"], "closed")
        self.cli("queue", "copy2", "Find comparable creators.", error="duplicate brief")
        self.cli("queue", "copy3", "Read comments again", "--scope", "comments", error="duplicate scope")
        self.assertEqual(len(self.cli("status")["tasks"]), 5)

    def test_wave_is_atomic_with_rollback_and_worker_limit(self):
        self.cli("new", "--goal", "Research", "--mode", "ultra", "--slots", "1")
        start = ["wave", "--member", "one", "high", "market", "Market size"]
        self.cli(*start, "--member", "two", "max", "audience", "Audience", error="slot")
        self.cli(*start, "--member", "two", "persistent", "audience", "Audience", error="effort")
        self.cli(*start, "--member", "one", "high", "audience", "Audience", error="name")
        self.assertEqual(self.cli("status")["tasks"], [])
        wave = self.cli(*start, "--member", "two", "max", "market", "Size of market")
        self.assertEqual(len(wave["reservations"]), 1)
        self.assertEqual(len(wave["reused"]), 1)
        self.cli("unreserve", "one")
        self.assertEqual(self.cli(*start)["reused"][0]["state"], "queued")
        self.reserve("one")

    def test_concurrent_waves_share_one_owner(self):
        self.cli("new", "--goal", "Research", "--mode", "ultra")
        def wave(name):
            return self.cli("wave", "--member", name, "high", "demand", f"Demand via {name}")
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(wave, ["a", "b", "c", "d", "e"]))
        owners = [t["name"] for r in results for t in r["reservations"]]
        self.assertEqual(len(owners), 1)
        self.assertEqual([t["owner"] for r in results for t in r["reused"]], owners * 4)

    def test_concurrent_source_claim_publish_reuse_and_release(self):
        self.cli("new", "--mode", "ultra", "--goal", "Research")
        names = ["comments", "formats", "creators", "intent", "trends"]
        args = ["wave"]
        for name in names:
            args.extend(("--member", name, "high", name, f"Study {name}"))
        self.cli(*args)
        ref = "https://example.org/Video?id=12"
        def claim(name):
            return self.cli("source", name, f"https://EXAMPLE.org/Video?id=12&utm_source={name}#top")
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(claim, names))
        actions = [r["action"] for r in results]
        self.assertCountEqual(actions, ["inspect"] + ["ask"] * 4)
        owner = names[actions.index("inspect")]
        self.assertTrue(all(r["owner"] == owner and r["ref"] == ref for r in results))
        peer = next(n for n in names if n != owner)
        self.cli("source", peer, ref, "--finding", "Overwritten", error="owner")
        self.cli("source", owner, "https://user@example.org/", error="credentials")
        self.assertEqual(self.cli("source", owner, ref, "--finding", "00:10 example")["action"], "recorded")
        for other in (ref.lower(), ref + "3", "clip:17"):
            self.assertEqual(self.cli("source", owner, other)["action"], "inspect")
        self.cli("report", owner, "Done")
        found = self.cli("source", peer, ref + "&fbclid=123")
        self.assertEqual((found["action"], found["finding"]), ("reuse", "00:10 example"))
        self.assertEqual(self.cli("source", peer, "clip:17")["action"], "inspect")
        self.cli("unreserve", peer)
        self.assertEqual(self.cli("source", "lead", "clip:17")["action"], "inspect")

    def test_old_duplicate_queue_promotes_only_one_owner(self):
        self.cli("new", "--goal", "Existing board")
        for n in ("a", "b"):
            self.cli("queue", n, "Review comments")
        self.cli("configure", "--mode", "ultra")
        self.reserve("b", error="duplicate")
        self.reserve("a")
        self.reserve("b", error="duplicate")

    def test_shared_search_includes_work_outside_the_visible_room(self):
        self.cli("new", "--goal", "Across rooms", "--mode", "ultra")
        jobs = ["wave"]
        for i in range(23):
            jobs.extend(("--member", f"agent{i}", "high", f"scope{i}", f"Question {i}"))
        self.cli(*jobs)
        self.cli("source", "agent22", "clip-77")
        self.cli("source", "agent22", "clip-77", "--finding", "Opening scene")
        self.cli("post", "agent22", "all", "Opening evidence ready")
        self.cli("post", "agent22", "agent0", "Opening follow-up")
        whole = self.cli("shared")
        self.assertEqual(len(whole["assignments"]), 23)
        self.assertEqual(whole["cursor"], 2)
        self.assertEqual(len(whole["announcements"]), 1)
        subset = self.cli("shared", "--query", "OPENING")
        self.assertEqual(subset["assignments"], [])
        self.assertEqual(subset["sources"][0]["owner"], "agent22")
        self.assertEqual(subset["announcements"][0]["text"], "Opening evidence ready")
        self.assertEqual(len(self.cli("read", "agent0")["events"]), 2)
        self.assertEqual(self.cli("status")["occupied"], 23)

    def test_automatic_team_size_in_every_mode(self):
        self.settings(self.cli("new", "--goal", "Review"), "quality", None)
        for index, mode in enumerate(("quality", "balanced", "economy", "ultra")):
            with self.subTest(mode=mode):
                lead = "persistent" if index % 2 else "selected"
                self.settings(self.cli("configure", "--mode", mode, "--lead", lead), mode, None, lead)
                wave = ["wave"]
                for n in range(5):
                    name = f"{mode}-{n}"
                    wave.extend(["--member", name, "medium", name, f"Review {name}"])
                self.assertEqual(len(self.cli(*wave)["reservations"]), 5)
                status = self.cli("status")
                self.settings(status, mode, None, lead)
                self.assertEqual(status["occupied"], (index + 1) * 5)

    def test_resume_previous_automatic_two(self):
        self.cli("new", "--goal", "Previous defaults")
        with sqlite3.connect(self.board) as db:
            db.execute("UPDATE board SET slots=2, slot_policy='auto'")
        db.close()
        self.settings(self.cli("start", "--no-panel"), "quality", None)
        for n in range(3):
            self.cli("queue", f"reader{n}", f"Review section {n}")
            self.reserve(f"reader{n}")
        self.assertEqual(self.cli("status")["occupied"], 3)

    def test_configured_cap_survives_mode_change(self):
        self.settings(self.cli("new", "--goal", "Review", "--mode", "ultra"), "ultra", None)
        self.settings(self.cli("status"), "ultra", None)
        self.settings(self.cli("configure", "--slots", "3"), "ultra", 3)
        self.settings(self.cli("configure", "--mode", "quality"), "quality", 3)

    def test_explicit_two_auto_and_live_downgrade(self):
        self.settings(self.cli("new", "--goal", "Review", "--slots", "2"), "quality", 2)
        self.settings(self.cli("configure", "--mode", "ultra"), "ultra", 2)
        for name in ("one", "two", "three", "next"):
            self.cli("queue", name, f"Review {name}")
        for name in ("one", "two"):
            self.reserve(name)
            self.cli("bind", name, f"thread-{name}")
        self.reserve("three", error="slot")
        self.settings(self.cli("configure", "--slots", "auto"), "ultra", None)
        self.reserve("three")
        self.cli("bind", "three", "thread-three")
        before = self.cli("status")
        self.settings(before, "ultra", None)
        self.settings(self.cli("configure", "--mode", "quality"), "quality", None)
        self.settings(self.cli("configure", "--slots", "2"), "quality", 2)
        after = self.cli("status")
        self.settings(after, "quality", 2)
        self.assertEqual(after["occupied"], 3)
        self.assertEqual(after["tasks"], before["tasks"])
        for name in ("one", "two"):
            self.reserve("next", error="slot")
            self.cli("close", name, f"thread-{name}", "Done")
        self.reserve("next")

    def test_explicit_one_and_write_overlap(self):
        new = self.cli("new", "--goal", "Edit", "--mode", "ultra", "--slots", "1")
        self.settings(new, "ultra", 1)
        self.cli("queue", "owner", "Edit docs", "--write", "docs")
        self.cli("queue", "page", "Edit page", "--write", "docs/page.md")
        self.cli("queue", "reader", "Review")
        self.reserve("owner")
        self.reserve("reader", error="slot")
        self.settings(self.cli("configure", "--mode", "balanced"), "balanced", 1)
        self.settings(self.cli("configure", "--slots", "auto"), "balanced", None)
        self.settings(self.cli("configure", "--mode", "ultra"), "ultra", None)
        self.reserve("reader")
        self.reserve("page", error="overlap")


if __name__ == "__main__":
    unittest.main(verbosity=2)
