"""Ultra research plans. Prepare real, distinct work before requesting native threads."""
import json
from pathlib import Path
import re
import sys

import work_claims


def require(test, message):
    if not test:
        raise ValueError(message)


def exists(db, table):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "repeated plan key: " + key)
        result[key] = value
    return result


def load_plan(path, efforts):
    """Parse before the write transaction, including when stdin is a slow pipe."""
    raw = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    groups = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    require(isinstance(groups, list) and groups, "expected an array of research groups")
    jobs = []
    names = set()
    for group in groups:
        require(isinstance(group, dict) and set(group) == {"group", "brief", "effort", "slices"},
                "each group needs group, brief, effort and slices")
        name, brief, slices = group["group"], group["brief"], group["slices"]
        valid = r"[a-z][a-z0-9_-]*"
        require(isinstance(name, str) and re.fullmatch(valid, name) and isinstance(brief, str)
                and brief.strip() and group["effort"] in efforts, "invalid group name, brief or effort")
        require(isinstance(slices, dict) and slices, "give each group concrete evidence slices")
        for index, (key, detail) in enumerate(slices.items()):
            require(re.fullmatch(valid, key) and isinstance(detail, str) and detail.strip(),
                    "use a stable lowercase key and nonempty evidence boundary")
            worker = name + "-" + key
            require(worker not in names, "ambiguous name " + worker)
            names.add(worker)
            jobs.append((index, name, worker, group["effort"], name + "/" + key,
                         brief.strip() + " — " + detail.strip()))
    # Round-robin first picks, then second picks, to avoid starving later groups.
    return sorted(jobs, key=lambda item: item[0])


def stage(db, jobs):
    db.execute("""CREATE TABLE IF NOT EXISTS research_jobs(
               member TEXT PRIMARY KEY, topic TEXT, effort TEXT)""")
    created, reused = [], []
    for _, topic, name, effort, scope, brief in jobs:
        key = work_claims.brief_key(brief, [])
        match = work_claims.matching_job(db, "ultra", scope, key)
        if match:
            reused.append({"name": name, **match})
            continue
        require(not db.execute("SELECT 1 FROM tasks WHERE name=?", (name,)).fetchone(),
                "choose a new name for a different task: " + name)
        db.execute("INSERT INTO tasks(name,brief,writes,scope,brief_key) VALUES(?,?,'[]',?,?)",
                   (name, brief, scope, key))
        db.execute("INSERT INTO research_jobs VALUES(?,?,?)", (name, topic, effort))
        created.append((name, brief, []))
    if created:
        db.execute("DELETE FROM completion")
    candidates = work_claims.similar_jobs_batch(db, created)
    return {"queued_names": [job[0] for job in created], "reused": reused,
            "similar": {k: v for k, v in candidates.items() if v}}


def record_bind(db):
    # No thread IDs on the panel. The peak counts bound, open slots including reports.
    if not exists(db, "binding_stats"):
        db.execute("CREATE TABLE binding_stats(launches INTEGER, peak INTEGER)")
        db.execute("INSERT INTO binding_stats SELECT count(thread)-1,0 FROM tasks")
    db.execute("""UPDATE binding_stats SET launches=launches+1,peak=max(peak,(
               SELECT count(thread) FROM tasks WHERE state IN ('reserved','reported')))""")


def metrics(db):
    result = dict(db.execute("""SELECT count(thread) AS recorded_binds,
             count(CASE WHEN state='reserved' AND thread IS NOT NULL THEN 1 END) AS bound_reserved,
             count(CASE WHEN state='reserved' AND thread IS NULL THEN 1 END) AS unbound_reserved,
             count(CASE WHEN state IN ('reserved','reported') THEN thread END) AS open_threads,
             count(CASE WHEN state='reported' THEN 1 END) AS reported,
             count(CASE WHEN state='queued' THEN 1 END) AS queued,
             count(CASE WHEN state='closed' THEN 1 END) AS closed FROM tasks""").fetchone())
    result["peak_open"] = None
    if exists(db, "binding_stats"):
        launches, peak = db.execute("SELECT launches,peak FROM binding_stats").fetchone()
        result.update(recorded_binds=launches, peak_open=peak)
    if exists(db, "research_jobs"):
        result["groups"] = {r[0]: {"planned": r[1], "queued": r[2]} for r in db.execute("""
            SELECT j.topic,count(*),sum(t.state='queued') FROM research_jobs j
            JOIN tasks t ON t.name=j.member GROUP BY j.topic ORDER BY min(j.rowid)""")}
        result["research_ready"] = sum(g["queued"] for g in result["groups"].values())
    if exists(db, "research_hold"):
        row = db.execute("SELECT reason FROM research_hold").fetchone()
        if row:
            result["hold"] = row[0]
    return result


def set_hold(db, reason, send):
    db.execute("CREATE TABLE IF NOT EXISTS research_hold(reason TEXT)")
    db.execute("DELETE FROM research_hold")
    db.execute("INSERT INTO research_hold VALUES(?)", (reason[:400],))
    send(db, "hold", "lead", "lead", "Paused bulk research dispatch · " + reason[:400])


def run(db, args, board, occupied, reserve, send):
    result = {}
    if args.plan is not None or args.take is not None or args.hold or args.resume:
        require(board["mode"] == "ultra", "research dispatch requires Ultra")
    if args.hold:
        set_hold(db, args.hold, send)
    if args.resume:
        require(metrics(db).get("hold"), "no research hold to clear")
        db.execute("DELETE FROM research_hold")
        send(db, "resume", "lead", "lead", "Research capacity rechecked · " + args.resume[:400])
    if args.plan is not None:
        result.update(stage(db, args.jobs))
    if args.take is not None:
        require(exists(db, "research_jobs"), "stage the research plan first")
        require(not metrics(db).get("hold"), "research on hold, recheck host capacity before resuming")
        room = board["slots"]
        if room is not None:
            room = max(0, room - occupied(db))
        if args.take != "auto":
            room = args.take if room is None else min(room, args.take)
        rows = db.execute("""SELECT member,effort,topic FROM research_jobs j JOIN tasks t ON t.name=j.member
                           WHERE state='queued' ORDER BY j.rowid LIMIT ?""",
                          (-1 if room is None else room,)).fetchall()
        result["reservations"] = [reserve(name, effort, topic) for name, effort, topic in rows]
    stats = metrics(db)
    remaining = board["slots"]
    if remaining is not None:
        remaining = max(0, remaining - occupied(db))
    return {**result, **stats, "board_slots_free": remaining}
