"""Exercise local Git clones in disposable repositories only. No worktrees or network."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(os.getenv("SWARM_TEST_SCRIPT", Path(__file__).resolve().parents[1] /
                        "swarm/scripts/board.py")).resolve().with_name("workspace.py")
spec = importlib.util.spec_from_file_location("workspace", SCRIPT)
workspace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workspace)


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="swarm copies ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "Bản nháp & notes"
        self.project.mkdir()
        self.board = self.root / "state" / ("a" * 32 + ".db")
        self.board.parent.mkdir()
        self.db = sqlite3.connect(self.board)
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE tasks(name TEXT PRIMARY KEY,state TEXT,writes TEXT,thread TEXT)")
        self.db.execute("""INSERT INTO tasks VALUES('writer','reserved','["file.txt"]',NULL)""")
        self.db.commit()

    def manage(self, action, name="writer"):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            return workspace.manage(self.db, self.project, self.board, name, action)

    def git(self, path, *args):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="file")
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
            cwd=path, env=env, encoding="utf-8", stderr=subprocess.STDOUT).strip()

    def revision(self, path, *parents):
        # Build synthetic history with plumbing, never commit in the user's checkout.
        self.git(path, "add", "--", ".")
        tree = self.git(path, "write-tree")
        sha = self.git(path, "commit-tree", tree, *parents, "-m", "fixture")
        self.git(path, "update-ref", "HEAD", sha)
        return sha

    def init(self):
        if not shutil.which("git"):
            self.skipTest("requires local Git")
        self.git(self.project, "init", "--template=")
        (self.project / "file.txt").write_bytes(b"base\n")
        (self.project / ".gitignore").write_bytes(b"ignored\n")
        return self.revision(self.project)

    def test_old_board_and_reservation_gate(self):
        self.assertEqual(workspace.paths(self.db), {})
        self.assertFalse(self.db.execute("PRAGMA table_info(workspaces)").fetchall())
        with self.assertRaisesRegex(ValueError, "unknown task"):
            self.manage("create", "absent")
        for state, writes in [("queued", '["a"]'), ("reported", '["a"]'),
                              ("closed", '["a"]'), ("reserved", "[]")]:
            with self.db:
                self.db.execute("UPDATE tasks SET state=?,writes=?", (state, writes))
            with self.assertRaisesRegex(ValueError, "reserved task"):
                self.manage("create")
        self.assertEqual(list(self.board.parent.glob("ws-*")), [])

    def test_board_cli_from_original_project(self):
        base = self.init()
        env = dict(os.environ, SWARM_STATE_DIR=str(self.root / "cli state"), PYTHONUTF8="1")
        board = None

        def run(*args):
            prefix = ["--board", board] if board else []
            result = subprocess.run(
                [sys.executable, "-B", SCRIPT.with_name("board.py"), *prefix, *args],
                cwd=self.project, env=env, capture_output=True, encoding="utf-8", timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            return json.loads(result.stdout)

        board = run("new", "--goal", "Exercise isolated author")["board"]
        run("queue", "writer", "Update file", "--write", "file.txt")
        run("reserve", "writer", "--effort", "medium")
        copy = run("workspace", "writer", "create")
        self.assertEqual(copy["base"], base)
        self.assertEqual(run("workspace", "writer", "status")["path"], copy["path"])
        self.assertTrue(run("workspace", "writer", "remove")["removed"])
        self.assertFalse(Path(copy["path"]).exists())

    def test_committed_snapshot_independent_objects_and_board_lifecycle(self):
        base = self.init()
        (self.project / "file.txt").write_bytes(b"keep staged")
        self.git(self.project, "add", "file.txt")
        (self.project / "file.txt").write_bytes(b"keep unstaged")
        (self.project / "private").write_bytes(b"keep untracked")
        before = self.git(self.project, "status", "--porcelain")
        with patch.dict(os.environ, {"GIT_DIR": str(self.root / "wrong")}):
            created = self.manage("create")
        path = Path(created["path"])
        self.assertEqual(created["base"], base)
        self.assertEqual(path.parent, self.board.parent)
        self.assertEqual(workspace.paths(self.db), {"writer": str(path)})
        self.assertEqual((path / "file.txt").read_text(), "base\n")
        self.assertFalse((path / "private").exists())
        self.assertEqual(self.git(path, "remote"), "")
        self.assertEqual(self.git(path, "rev-parse", "--abbrev-ref", "HEAD"), "HEAD")
        obj = Path(".git/objects") / base[:2] / base[2:]
        if (path / obj).exists():
            self.assertFalse((path / obj).samefile(self.project / obj))
        staged_blob = self.git(self.project, "rev-parse", ":file.txt")
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(path, "cat-file", "-e", staged_blob)
        with self.assertRaisesRegex(ValueError, "already registered"):
            self.manage("create")
        status = self.manage("status")
        self.assertEqual(status["path"], str(path))
        self.assertTrue(status["removable"])
        self.assertFalse(status["dirty"])
        with self.db:
            self.db.execute("UPDATE tasks SET thread='author'")
        with self.assertRaisesRegex(ValueError, "close"):
            self.manage("remove")
        with self.db:
            self.db.execute("UPDATE tasks SET state='closed'")
        self.assertTrue(self.manage("remove")["removed"])
        self.assertFalse(path.exists())
        self.assertEqual(workspace.paths(self.db), {})
        self.assertEqual(before, self.git(self.project, "status", "--porcelain"))
        self.assertEqual((self.project / "file.txt").read_bytes(), b"keep unstaged")
        self.assertEqual(self.git(self.project, "show", ":file.txt"), "keep staged")

    def test_uninitialized_submodule_contents_prevent_removal(self):
        base = self.init()
        (self.project / ".gitmodules").write_bytes(b'[submodule "vendor"]\npath = vendor\nurl = ../sample\n')
        self.git(self.project, "add", ".gitmodules")
        self.git(self.project, "update-index", "--add", "--cacheinfo", f"160000,{base},vendor")
        tree = self.git(self.project, "write-tree")
        sha = self.git(self.project, "commit-tree", tree, "-p", base, "-m", "gitlink")
        self.git(self.project, "update-ref", "HEAD", sha)
        path = Path(self.manage("create")["path"])
        note = path / "vendor" / "notes.txt"
        note.parent.mkdir(exist_ok=True)
        note.write_bytes(b"personal notes")
        self.assertTrue(self.manage("status")["dirty"])
        with self.assertRaisesRegex(ValueError, "review"):
            self.manage("remove")
        self.assertEqual(note.read_bytes(), b"personal notes")
        note.unlink()
        self.assertTrue(self.manage("remove")["removed"])

    def test_changes_and_hidden_files_block_removal(self):
        self.init()
        path = Path(self.manage("create")["path"])
        for name in ("untracked", "ignored", "file.txt"):
            with self.subTest(name=name):
                target = path / name
                target.write_bytes(b"valuable")
                self.assertTrue(self.manage("status")["dirty"])
                with self.assertRaisesRegex(ValueError, "review"):
                    self.manage("remove")
                self.assertEqual(target.read_bytes(), b"valuable")
                if name != "file.txt":
                    target.unlink()
        self.git(path, "update-index", "--assume-unchanged", "file.txt")
        with self.assertRaisesRegex(ValueError, "review"):
            self.manage("remove")
        self.git(path, "update-index", "--no-assume-unchanged", "file.txt")
        self.git(path, "add", "file.txt")
        with self.assertRaisesRegex(ValueError, "review"):
            self.manage("remove")
        self.assertEqual(workspace.paths(self.db), {"writer": str(path)})

    def test_new_history_survives_even_after_return_to_base(self):
        base = self.init()
        path = Path(self.manage("create")["path"])
        (path / "file.txt").write_bytes(b"authored")
        sha = self.revision(path, "-p", base)
        with self.assertRaisesRegex(ValueError, "review"):
            self.manage("remove")
        self.git(path, "checkout", "--detach", base)
        self.assertTrue(self.manage("status")["extra_commits"])
        with self.assertRaisesRegex(ValueError, "review"):
            self.manage("remove")
        self.assertEqual(self.git(path, "show", sha + ":file.txt"), "authored")
        archive = self.root / "archive"
        path.rename(archive)
        self.assertTrue(self.manage("status")["missing"])
        self.assertTrue(self.manage("remove")["missing"])
        self.assertEqual(self.git(archive, "show", sha + ":file.txt"), "authored")

    def test_parallel_copies_and_reviewed_patch(self):
        base = self.init()
        with self.db:
            self.db.execute("""INSERT INTO tasks VALUES('other','reserved','["other.txt"]',NULL)""")
        first = Path(self.manage("create")["path"])
        second = Path(self.manage("create", "other")["path"])
        self.assertNotEqual(first, second)
        (first / "file.txt").write_bytes(b"review me\n")
        (second / "other.txt").write_bytes(b"independent\n")
        self.assertFalse((first / "other.txt").exists())
        self.assertEqual((second / "file.txt").read_text(), "base\n")
        self.assertEqual((self.project / "file.txt").read_text(), "base\n")
        change = self.root / "author.patch"
        self.git(first, "diff", "--binary", "--no-ext-diff", "--no-textconv",
                 "--output=" + str(change), base, "--", "file.txt")
        self.git(self.project, "apply", "--check", str(change))
        self.git(self.project, "apply", str(change))
        self.assertEqual((self.project / "file.txt").read_text(), "review me\n")
        self.assertFalse((self.project / "other.txt").exists())
        self.assertEqual(set(workspace.paths(self.db)), {"writer", "other"})
        self.assertTrue(self.manage("status")["dirty"])

    def test_requires_committed_project_root_and_external_state(self):
        if not shutil.which("git"):
            self.skipTest("requires local Git")
        self.git(self.project, "init", "--template=")
        with self.assertRaisesRegex(ValueError, "rev-parse"):
            self.manage("create")
        self.revision(self.project)
        root = self.project
        self.project = root / "nested"
        self.project.mkdir()
        with self.assertRaisesRegex(ValueError, "project root"):
            self.manage("create")
        self.project = root
        self.board = root / "internal.db"
        with self.assertRaisesRegex(ValueError, "outside"):
            self.manage("create")
        self.assertEqual(workspace.paths(self.db), {})

    def test_name_is_data_and_replacement_is_preserved(self):
        self.init()
        name = "../outside; ' & --help"
        with self.db:
            self.db.execute("UPDATE tasks SET name=?", (name,))
        path = Path(self.manage("create", name)["path"])
        self.assertRegex(path.name, r"^ws-[0-9a-f]{32}$")
        self.assertEqual(path.parent, self.board.parent)
        (path / ".git/swarm-owner").write_text("different clone")
        with self.assertRaisesRegex(ValueError, "replaced"):
            self.manage("remove", name)
        with self.db:
            self.db.execute("UPDATE workspaces SET path=?", (str(self.project),))
        with self.assertRaisesRegex(ValueError, "invalid workspace"):
            self.manage("remove", name)
        self.assertTrue((self.project / "file.txt").exists())

    def test_collision_and_checkout_failure_leave_no_registration(self):
        self.init()
        occupied = self.board.parent / ("ws-" + "0" * 32)
        occupied.mkdir()
        with patch.object(workspace.uuid, "uuid4") as identifier:
            identifier.return_value.hex = "0" * 32
            with self.assertRaises(FileExistsError):
                self.manage("create")
        self.assertTrue(occupied.is_dir())
        with patch.object(workspace, "_head", return_value="0" * 40):
            with self.assertRaisesRegex(ValueError, "checkout"):
                self.manage("create")
        self.assertEqual(list(self.board.parent.glob("ws-*")), [occupied])
        self.assertEqual(workspace.paths(self.db), {})


if __name__ == "__main__":
    unittest.main()
