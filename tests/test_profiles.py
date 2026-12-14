"""Black-box model and effort checks on disposable boards and their loopback panels."""

import json
import os
from pathlib import Path
import tempfile
import unittest

if __package__:
    from . import test_panel
else:
    import test_panel


ASTRA = "gpt-6.3-astra"
OTHER = "gpt-5.4-mini"
THREAD = "private-review-thread-81"
SECOND = "private-notes-thread-92"


def profile(model, effort=None, source="thread"):
    return {"model": model, "effort": effort, "source": source}


class ProfileTests(unittest.TestCase):
    # Share the loopback client and process cleanup without inheriting the panel tests.
    cli = test_panel.PanelTest.cli
    stop_panel = test_panel.PanelTest.stop_panel
    start_panel = test_panel.PanelTest.start
    request = test_panel.PanelTest.request
    state = test_panel.PanelTest.state

    def start_board(self, *settings):
        temp = tempfile.TemporaryDirectory(prefix="swarm profiles ")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.project = root / "project"
        self.project.mkdir()
        self.env = {**os.environ, "SWARM_STATE_DIR": str(root / "state"), "PYTHONUTF8": "1"}
        self.launched = set()
        run = self.cli(test_panel.BOARD, "start", "--goal", "Review draft", "--no-panel", *settings)
        self.assertIsNone(run["panel"])
        self.board = run["board"]
        self.assertTrue(Path(self.board).resolve(strict=True).is_relative_to(root / "state"))
        self.start_panel()

    def command(self, *args, fails=False):
        return self.cli(test_panel.BOARD, "--board", self.board, *args, fails=fails)

    def assert_spawn(self, reservation, effort):
        self.assertEqual(reservation["spawn_args"], {
            "agent_type": "default", "fork_context": False, "reasoning_effort": effort,
        })

    def reserve_review(self):
        self.command("queue", "review", "Check citations")
        self.assert_spawn(self.command("reserve", "review", "--effort", "low"), "low")

    def assert_views(self, profiles, **requested):
        status = self.command("status")
        panel = self.state()
        for source, view in (("status", status), ("panel", panel)):
            self.assertEqual(view.get("profiles", {}), profiles, source)
            self.assertEqual({t["name"]: t["requested_effort"] for t in view["tasks"]},
                             requested, source)
        self.assertEqual(panel["occupied"], status["occupied"])
        public = {t["name"]: t for t in panel["tasks"]}
        for task in status["tasks"]:
            row = public[task["name"]]
            self.assertEqual(row["state"], task["state"])
            self.assertIs(row["bound"], task["thread"] is not None)
            self.assertNotIn("thread", row)
        body = json.dumps(panel)
        for private_id in (THREAD, SECOND):
            self.assertNotIn(private_id, body)
        return panel

    def test_thread_settings_are_independent_of_dispatch(self):
        self.start_board("--model", ASTRA, "--effort", "max")
        lead = profile(ASTRA, "max")
        self.assert_views({"lead": lead})
        self.reserve_review()
        self.assert_views({"lead": lead}, review="low")
        self.command("bind", "review", THREAD, "--model", OTHER, "--effort", "xhigh")
        self.assert_views({"lead": lead, "review": profile(OTHER, "xhigh")}, review="low")

    def test_old_assignments_stay_unknown_when_lead_metadata_arrives(self):
        self.start_board("--lead", "persistent")
        self.reserve_review()
        self.command("bind", "review", THREAD)
        self.assert_views({}, review="low")
        self.command("profile", "lead", "--model", ASTRA)
        self.assert_views({"lead": profile(ASTRA)}, review="low")

    def test_model_label_and_provenance_survive_rejected_edits(self):
        self.start_board()
        label = "Lab/Review Mini (Preview)"
        self.command("profile", "lead", "--model", label, "--effort", "medium",
                     "--model-source", "requested")
        expected = {"lead": profile(label, "medium", "requested")}
        self.assert_views(expected)
        for invalid in (("--model", "  "), ("--model", ASTRA, "--model-source", "guessed")):
            with self.subTest(invalid=invalid):
                self.command("profile", "lead", *invalid, fails=True)
                self.assert_views(expected)
        self.command("profile", "lead", "--model", ASTRA, "--effort", "max")
        self.assert_views({"lead": profile(ASTRA, "max")})

    def test_requested_and_inherited_labels_then_thread_confirmation(self):
        self.start_board("--model", ASTRA)
        wave = self.command("wave", "--member", "review", "low", "citations", "Check citations",
                            "--member", "notes", "medium", "summary", "Summarize changes")
        jobs = {job["name"]: job for job in wave["reservations"]}
        self.assert_spawn(jobs["review"], "low")
        self.assert_spawn(jobs["notes"], "medium")
        self.command("bind", "review", THREAD)
        self.command("bind", "notes", SECOND)
        self.command("profile", "review", "--thread", THREAD, "--model", OTHER,
                     "--effort", "low", "--model-source", "requested")
        self.command("profile", "notes", "--thread", SECOND, "--model", ASTRA,
                     "--model-source", "inherited")
        expected = {"lead": profile(ASTRA), "review": profile(OTHER, "low", "requested"),
                    "notes": profile(ASTRA, None, "inherited")}
        self.assert_views(expected, review="low", notes="medium")
        self.command("profile", "review", "--thread", THREAD, "--model", ASTRA,
                     "--effort", "high", "--model-source", "thread")
        expected["review"] = profile(ASTRA, "high")
        self.assert_views(expected, review="low", notes="medium")

    def test_worker_requires_exact_bound_thread(self):
        self.start_board()
        self.reserve_review()
        update = ("profile", "review", "--model", OTHER, "--effort", "high")
        self.command(*update, "--thread", THREAD, fails=True)
        self.assert_views({}, review="low")
        self.command("bind", "review", THREAD, "--model", ASTRA)
        for extra in ((), ("--thread", THREAD.upper()), ("--thread", SECOND)):
            with self.subTest(extra=extra):
                self.command(*update, *extra, fails=True)
                self.assert_views({"review": profile(ASTRA)}, review="low")
        self.command(*update, "--thread", THREAD)
        self.assert_views({"review": profile(OTHER, "high")}, review="low")

    def test_closed_worker_profile_can_be_corrected_without_reopening(self):
        self.start_board()
        self.reserve_review()
        self.command("bind", "review", THREAD, "--model", ASTRA, "--effort", "max")
        self.command("report", "review", "Checked")
        self.command("close", "review", THREAD, "Verified")
        self.assert_views({"review": profile(ASTRA, "max")}, review="low")
        self.command("profile", "review", "--thread", THREAD, "--model", OTHER)
        panel = self.assert_views({"review": profile(OTHER)}, review="low")
        self.assertEqual(panel["occupied"], 0)
        self.assertEqual(panel["tasks"][0]["state"], "closed")
        self.assertEqual(panel["tasks"][0]["reason"], "Verified")


if __name__ == "__main__":
    unittest.main()
