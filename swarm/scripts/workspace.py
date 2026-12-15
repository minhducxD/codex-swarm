"""Opt-in local author clones. The board owns the SQLite transaction and task lifecycle."""

import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import uuid


def paths(db):
    """Read assignments without migrating old boards or touching Git."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='workspaces'").fetchone():
        return {}
    return dict(db.execute("SELECT name,path FROM workspaces"))


def _git(cwd, *args):
    # Do not inherit a different index/worktree, global filters, URL rewrites or hooks.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
               GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1")
    result = subprocess.run(["git", "-c", "core.fsmonitor=false", *args], cwd=cwd,
                            env=env, stdin=subprocess.DEVNULL, capture_output=True)
    # Status can warn about an unreadable directory while still returning zero.
    if result.returncode or (args[0] == "status" and result.stderr):
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise ValueError(f"git {args[0]} failed: {detail}")
    return result.stdout


def _root(project):
    if project.drive.startswith("\\\\") or _git(project, "rev-parse", "--show-prefix").strip(b"\r\n"):
        raise ValueError("expected a local Git project root")
    if _git(project, "rev-parse", "--is-inside-work-tree").strip() != b"true":
        raise ValueError("expected a Git working directory")


def _head(path):
    return _git(path, "rev-parse", "--verify", "HEAD^{commit}").strip().decode("ascii")


def _readonly_error(func, target, exc):
    # Windows Git marks loose objects and packs read-only.
    if (os.name != "nt" or func not in (os.remove, os.unlink)
            or not isinstance(exc[1], PermissionError) or os.path.islink(target)
            or os.stat(target).st_nlink != 1):
        raise exc[1]
    os.chmod(target, stat.S_IWRITE)
    func(target)


def _create(db, project, board, name, path):
    _root(project)
    if path.is_relative_to(project):
        raise ValueError("place SWARM_STATE_DIR outside the project")
    base = _head(project)
    path.mkdir(mode=0o700)  # Atomic, never reuse an existing directory.
    try:
        _git(project, "clone", "--no-local", "--no-checkout", "--no-tags",
             "--single-branch", "--no-recurse-submodules", "--template=", "--", str(project), str(path))
        if (path / ".git/objects/info/alternates").exists():
            raise ValueError("cannot isolate a repository with borrowed Git objects")
        _git(path, "remote", "remove", "origin")
        _git(path, "checkout", "--detach", base, "--")
        if _head(path) != base or _git(path, "remote"):
            raise ValueError("workspace checkout differs from the requested revision")
        with (path / ".git/swarm-owner").open("x", encoding="ascii") as marker:
            json.dump([board.name, name, path.name, base], marker)
        db.execute("INSERT INTO workspaces(name,path,base) VALUES(?,?,?)", (name, str(path), base))
    except Exception:
        shutil.rmtree(path, onerror=_readonly_error)
        raise
    return base


def _occupied_submodule(path):
    # Git can report a clean tree even with personal files in an uninitialized submodule.
    for entry in _git(path, "ls-files", "--stage", "-z").split(b"\0"):
        if not entry.startswith(b"160000 "):
            continue
        target = path / os.fsdecode(entry.split(b"\t", 1)[1])
        try:
            info = target.lstat()
        except FileNotFoundError:
            continue
        if (not stat.S_ISDIR(info.st_mode) or target.resolve(strict=True) != target
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or any(target.iterdir())):
            return True
    return False


def _inspect(path, board, name, base):
    git = path / ".git"
    marker = git / "swarm-owner"
    if (not path.is_dir() or not git.is_dir() or not marker.is_file()
            or marker.resolve(strict=True) != marker
            or marker.read_text(encoding="ascii") != json.dumps([board.name, name, path.name, base])):
        raise ValueError("workspace missing or replaced, check the saved path before cleanup")
    _root(path)
    head = _head(path)
    changes = _git(path, "status", "--porcelain=v1", "-z", "--untracked-files=all",
                   "--ignored", "--ignore-submodules=none")
    # A clean status can still hide skip-worktree files, stashes or abandoned commits.
    masked = any(entry and not entry.startswith(b"H ") for entry in
                 _git(path, "ls-files", "-v", "-z").split(b"\0"))
    masked = masked or _occupied_submodule(path)
    commits = _git(path, "rev-list", "-1", "--all", "--reflog", "--not", base)
    protected = any((git / item).exists() for item in (
        "worktrees", "modules", "index.lock", "MERGE_HEAD", "CHERRY_PICK_HEAD",
        "REVERT_HEAD", "rebase-merge", "rebase-apply", "sequencer", "BISECT_START"))
    return {"head": head, "dirty": bool(changes) or masked, "extra_commits": bool(commits),
            "removable": head == base and not (changes or masked or commits or protected)}


def manage(db, project, board_path, name, action):
    """Called from the original project under the board's immediate transaction."""
    if action not in ("create", "status", "remove"):
        raise ValueError("unknown workspace action")
    project, board = Path(project).resolve(), Path(board_path).resolve()
    db.execute("""CREATE TABLE IF NOT EXISTS workspaces(
        name TEXT PRIMARY KEY, path TEXT NOT NULL UNIQUE, base TEXT NOT NULL)""")
    task = db.execute("SELECT state,writes,thread FROM tasks WHERE name=?", (name,)).fetchone()
    if not task:
        raise ValueError("unknown task")
    state, writes, thread = task
    row = db.execute("SELECT path,base FROM workspaces WHERE name=?", (name,)).fetchone()
    if action == "create":
        if state != "reserved" or not json.loads(writes):
            raise ValueError("workspace requires a reserved task with declared writes")
        if row:
            raise ValueError("workspace already registered, use status")
        path = board.parent / ("ws-" + uuid.uuid4().hex)
        base = _create(db, project, board, name, path)
        return {"name": name, "path": str(path), "base": base}

    if not row:
        raise ValueError("no workspace registered for this task")
    saved, base = row
    path = Path(saved)
    if (path.parent != board.parent or not re.fullmatch(r"ws-[0-9a-f]{32}", path.name)
            or path.is_relative_to(project) or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", base)):
        raise ValueError("invalid workspace record")
    result = {"name": name, "path": saved, "base": base}
    if action == "remove" and thread is not None and state != "closed":
        raise ValueError("close the bound worker before removal")
    try:
        path.lstat()
    except FileNotFoundError:
        # A lead can archive an entire clone elsewhere, then clear its old registration.
        result.update(missing=True, removable=False)
    else:
        result.update(_inspect(path, board, name, base))
        if thread is not None and state != "closed":
            result["removable"] = False
        if action == "remove":
            if not result["removable"]:
                raise ValueError("workspace has changes, commits or other Git state, review or archive it first")
            shutil.rmtree(path, onerror=_readonly_error)
    if action == "remove":
        db.execute("DELETE FROM workspaces WHERE name=?", (name,))
        return {"name": name, "path": saved, "removed": True, "missing": result.get("missing", False)}
    return result
