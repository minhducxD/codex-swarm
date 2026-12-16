"""Advisory local swarm board. The coordinator manages native threads and file access."""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path, PureWindowsPath

import controls
import handoffs
import research
import peer_questions
import coordination as coord
import work_claims


SCHEMA = """
PRAGMA journal_mode=WAL;
BEGIN IMMEDIATE;
CREATE TABLE board(project TEXT, path TEXT, goal TEXT, slots INTEGER, slot_policy TEXT);
CREATE TABLE tasks(
    name TEXT PRIMARY KEY, brief TEXT, writes TEXT, state TEXT DEFAULT 'queued',
    thread TEXT, reason TEXT
);
CREATE UNIQUE INDEX live_thread ON tasks(thread) WHERE state != 'closed';
CREATE TABLE events(
    id INTEGER PRIMARY KEY, kind TEXT, sender TEXT, recipient TEXT, text TEXT
);
"""
ACTIVE = ("reserved", "reported")
MODES = {
    "ultra": (
        "Maximize quality and speed together across independent outcomes. Assign area captains, "
        "an integration owner and independent checks where needed. For broad research use research --plan with "
        "multiple disjoint evidence slices per major topic. Check overlap, then use research "
        "--take auto or the number of free slots. Launch all distinct ready workers before "
        "waiting, refill after each closure and verify the strongest claims independently. "
        "Explain unused capacity. Respect user limits, host capacity and rate limits."
    ),
    "quality": (
        "Prioritize the best finished result. Favor max for creative direction, difficult "
        "implementation and consequential critique. Spend less on tightly specified or "
        "mechanical work. Inspect the produced result before accepting it."
    ),
    "balanced": (
        "Balance quality, elapsed time and usage. Start from high for substantial work. "
        "Raise effort for complexity or costly mistakes, lower it for routine checks."
    ),
    "economy": (
        "Minimize total usage while meeting the same acceptance checks. Prefer tools or "
        "one worker at low or medium for clear tasks. Raise effort when risks, uncertainty "
        "or repeated rework make a deeper pass worthwhile."
    ),
}
LEADS = ("selected", "persistent")
EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
DEFAULT_MODE = "quality"
DEFAULT_LEAD = "selected"
LEGACY_DEFAULT_SLOTS = 2
DECISION_FIELDS = ("requested_effort", "mode_at_reservation", "lead_at_reservation", "basis")


def add_routing(db):
    """Run inside a write transaction. Existing thread decisions stay unknown."""
    db.execute("ALTER TABLE board ADD COLUMN mode TEXT NOT NULL DEFAULT 'quality'")
    db.execute("ALTER TABLE board ADD COLUMN lead TEXT NOT NULL DEFAULT 'selected'")
    for name in DECISION_FIELDS:
        db.execute(f"ALTER TABLE tasks ADD COLUMN {name} TEXT")


def routing(mode, lead, slot_request):
    # Only the coordinator chooses an effort. The lead field records intent, not a model switch.
    require(mode in MODES and lead in LEADS, "invalid routing settings")
    automatic = slot_request == "auto"
    slots = None if automatic else slot_request
    require(automatic or (type(slots) is int and 0 < slots < 2**63),
            "invalid board capacity")
    return {"mode": mode, "lead": lead, "guidance": MODES[mode] +
            " Stay available to coordinate. Delegate production, verification and corrections. "
            "Use link for required inputs and brief before dispatch. Keep useful authors open for rechecks.",
            "slots": slots, "slot_policy": "auto" if automatic else "explicit"}


def current_slots(config):
    # Earlier boards stored the effective count alone. Preserve nonstandard counts.
    policy = config.get("slot_policy")
    if policy == "auto" or (policy is None and config["slots"] == LEGACY_DEFAULT_SLOTS):
        return "auto"
    return config["slots"]


def parse_slots(text):
    if text == "auto":
        return text
    value = int(text)
    if not 0 < value < 2**63:
        raise argparse.ArgumentTypeError("slots must be positive or auto")
    return value


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)

    def print_help(self, file=None):
        print(json.dumps({"help": self.format_help()}), file=file)


def profile_args(command, required=False):
    command.add_argument("--model", required=required, help="Record a model ID for display only")
    command.add_argument("--effort", help="Reasoning setting from the same metadata")
    command.add_argument("--model-source", choices=("thread", "requested", "inherited"),
                         help="Provenance of this model ID (default: thread)")


def save_profile(db, name, args):
    """A separate record keeps observed settings independent of scheduling choices."""
    db.execute("""CREATE TABLE IF NOT EXISTS member_profiles(
        member TEXT PRIMARY KEY, model TEXT NOT NULL, effort TEXT, source TEXT NOT NULL)""")
    db.execute("""INSERT INTO member_profiles VALUES(?,?,?,?)
        ON CONFLICT(member) DO UPDATE SET model=excluded.model, effort=excluded.effort,
        source=excluded.source WHERE excluded.source='thread' OR member_profiles.source!='thread'""",
               (name, args.model.strip(), args.effort.strip() if args.effort else None,
                args.model_source or "thread"))


def profiles(db, name=None):
    # Avoid a migration or any inferred model on historical boards.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='member_profiles'").fetchone():
        return {}
    rows = db.execute("SELECT member,model,effort,source FROM member_profiles WHERE ? IS NULL OR member=?",
                      (name, name))
    return {row["member"]: {k: row[k] for k in ("model", "effort", "source")} for row in rows}


def arguments():
    parser = Parser(allow_abbrev=False, description=__doc__)
    parser.add_argument("--board", type=Path)
    commands = parser.add_subparsers(dest="cmd", required=True)
    coord.arguments(commands, EFFORTS)
    research_parser = commands.add_parser("research", allow_abbrev=False,
        help="Inspect worker counts, stage Ultra evidence slices or refill available slots")
    options = research_parser.add_mutually_exclusive_group()
    options.add_argument("--plan", metavar="FILE", help="UTF-8 JSON research plan, or - for stdin")
    options.add_argument("--hold", metavar="REASON", help="Pause bulk dispatch during a rate limit")
    options.add_argument("--resume", metavar="EVIDENCE", help="Clear a research hold after checking capacity")
    options.add_argument("--take", type=parse_slots, metavar="N|auto", help="Reserve from the staged queue")
    new = commands.add_parser("new", allow_abbrev=False)
    new.add_argument("--goal", required=True)
    start = commands.add_parser("start", allow_abbrev=False,
                                help="Create or reopen a swarm and prepare its local panel")
    start.add_argument("--goal", help="Goal of a new run. Omit when resuming with --board")
    start.add_argument("--no-panel", action="store_true", help="Keep this invocation headless")
    profile_args(start)
    configure = commands.add_parser("configure", allow_abbrev=False)
    for command in (new, configure, start):
        command.add_argument("--mode", choices=tuple(MODES))
        command.add_argument("--slots", type=parse_slots, metavar="N|auto",
                             help="Set a positive worker limit or use auto for no board limit in any mode")
        command.add_argument("--lead", choices=LEADS,
                             help="Record the intended lead setting. Select Persistent in the host if available.")
    new.set_defaults(mode=DEFAULT_MODE, lead=DEFAULT_LEAD, slots="auto")
    wave = commands.add_parser("wave", allow_abbrev=False,
                               help="Reserve independent read-only assignments in one transaction")
    wave.add_argument("--member", nargs=4, action="append", required=True,
                      metavar=("NAME", "EFFORT", "SCOPE", "BRIEF"))
    for command, fields in {
        "ask": "name peer text", "wake": "name number", "answer": "name number text", "escalate": "name number",
        "link": "author recipient text", "unlink": "author recipient text",
        "accept": "recipient author number text", "brief": "name", "repair": "name number",
        "event": "number", "notify": "name number",
        "status": "", "shared": "", "queue": "name text", "reserve": "name",
        "bind": "name thread", "profile": "name", "unreserve": "name", "report": "name text",
        "revise": "name text", "close": "name thread text",
        "post": "sender recipient text", "read": "who", "source": "name ref", "ack": "name number text",
    }.items():
        sub = commands.add_parser(command, allow_abbrev=False)
        for field in fields.split():
            sub.add_argument(field, type=int if field == "number" else str)
        if command in ("bind", "profile"):
            profile_args(sub, required=command == "profile")
        if command == "profile":
            sub.add_argument("--thread", help="Matching worker thread ID, omitted for the lead")
        if command == "status":
            sub.add_argument("--member", help="Show one assignment and the total occupied count")
        if command == "shared":
            sub.add_argument("--query", help="Find an assignment, shared source or announcement")
        if command == "queue":
            coord.team_args(sub)
            sub.add_argument("--write", action="append", default=[], metavar="REL")
            sub.add_argument("--scope", help="Stable identifier for the question, audience and source set")
        if command == "source":
            sub.add_argument("--finding", help="Publish a reusable finding after inspecting the source")
        if command == "reserve":
            sub.add_argument("--effort", required=True, choices=EFFORTS,
                             help="Effort the lead selected for this worker")
            sub.add_argument("--basis", help="Short task characteristic, e.g. composition review")
        if command in ("read", "post"):
            sub.add_argument("--channel", help="Send to a channel, or explicitly read its history")
        if command == "read":
            sub.add_argument("--after", type=int, default=0)
            sub.add_argument("--wait", type=float, default=0)

    args = parser.parse_args()
    for key, value in vars(args).items():
        if isinstance(value, str):
            require(value.strip(), f"empty {key}")
    if args.cmd in ("start", "bind", "profile"):
        require(args.model or not (args.effort or args.model_source), "provide --model with profile settings")
        for value in (args.model, args.effort):
            require(not value or (len(value) <= 160 and value.isprintable()), "invalid model or effort")
    if args.cmd == "start":
        if args.board is None:
            require(args.goal, "start requires a goal or an existing --board")
        else:
            require(args.board.is_absolute(), "absolute --board required")
            require(not any((args.goal, args.mode, args.lead, args.slots)),
                    "resume with --board only, use configure for changes")
    elif args.cmd == "new":
        require(args.board is None, "new does not accept --board")
    else:
        require(args.board and args.board.is_absolute(), "absolute --board required")
    if args.cmd == "configure":
        require(args.mode or args.lead or args.slots, "provide --mode, --lead or --slots")
    if args.cmd == "research" and args.plan is not None:
        args.jobs = research.load_plan(args.plan, EFFORTS)
    if args.cmd == "read":
        require(0 <= args.wait <= 60, "wait must be between 0 and 60 seconds")
        require(args.after >= 0, "after must be nonnegative")
    return args


def board_path(project, path):
    local = os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "state"
    base = Path(os.environ.get("SWARM_STATE_DIR") or Path(local) / "CodexSwarm")
    folder = base.expanduser().resolve() / hashlib.sha256(os.fsencode(project)).hexdigest()[:20]
    require(not folder.drive.startswith("\\\\") and folder.resolve() == folder,
            "expected a local project state directory")
    if path is None:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = folder / (uuid.uuid4().hex + ".db")
        path.touch(mode=0o600, exist_ok=False)
    else:
        require(path.parent == folder and re.fullmatch(r"[0-9a-f]{32}\.db", path.name)
                and path.is_file() and path.resolve(strict=True) == path,
                "invalid board path for this project")
    return path


def claims(project, writes):
    # Re-resolve on reservation in case links changed since queueing.
    paths = set()
    for raw in writes:
        win = PureWindowsPath(raw)
        require(raw.strip() and not win.anchor and ":" not in raw,
                "writes must be project-relative paths")
        # Win32 can silently strip these even when the target does not yet exist.
        require(all(p == ".." or not p.endswith((" ", ".")) for p in win.parts),
                "write components cannot end in spaces or dots")
        target = (project / raw.replace("\\", "/")).resolve()
        require(target.is_relative_to(project), "write outside project")
        paths.add(Path(str(target.relative_to(project)).casefold()))
    return paths


def task(row):
    item = dict(row)
    item["writes"] = json.loads(item["writes"])
    item.pop("brief_key", None)
    item.setdefault("scope", None)
    for field in DECISION_FIELDS:
        item.setdefault(field, None)
    return item


def send(db, kind, sender, recipient, text):
    event = db.execute("INSERT INTO events(kind,sender,recipient,text) VALUES(?,?,?,?)",
                       (kind, sender, recipient, text))
    return {"id": event.lastrowid}


def member(db, name):
    return name == "lead" or db.execute("SELECT 1 FROM tasks WHERE name=?", (name,)).fetchone()


def occupied_count(db):
    return db.execute("SELECT count(*) FROM tasks WHERE state IN (?,?)", ACTIVE).fetchone()[0]


def require_room(db, board, count):
    if board["slots"] is not None:
        require(occupied_count(db) + count <= board["slots"], "not enough free worker slots")


def with_spawn_args(item):
    # Codex accepts spawn_args. Other hosts use requested_effort with their own native tools.
    return {**item, "spawn_args": {"agent_type": "default", "fork_context": False,
                                   "reasoning_effort": item["requested_effort"]}}


def reserve_readers(db, members, board):
    """Prepare a batch atomically. Only the lead can start native threads."""
    reservations, reused = [], []
    names = set()
    for name, effort, scope, brief in members:
        require(name.strip() and name.casefold() not in ("lead", "all", "@panel"), "invalid member name")
        require(name not in names, "repeated member name")
        names.add(name)
        require(brief.strip() and scope.strip(), "empty scope or brief")
        require(effort in EFFORTS, "unknown worker effort")
        scope = work_claims.normalize(scope)
        key = work_claims.brief_key(brief, [])
        match = work_claims.matching_job(db, board["mode"], scope, key)
        if match:
            reused.append({"name": name, **match})
            continue
        db.execute("""INSERT INTO tasks(name,brief,scope,brief_key,writes,state,requested_effort,
                      mode_at_reservation,lead_at_reservation)
                      VALUES(?,?,?,?,'[]','reserved',?,?,?)""",
                   (name, brief, scope, key, effort, board["mode"], board["lead"]))
        row = db.execute("SELECT * FROM tasks WHERE name=?", (name,)).fetchone()
        reservations.append(with_spawn_args(task(row)))
    # Count only distinct work. A failed check rolls back the entire batch.
    if reservations:
        require_room(db, board, 0)
    candidates = work_claims.similar_jobs_batch(db, [(t["name"], t["brief"], []) for t in reservations])
    for t in reservations:
        coord.pulse(db, t["name"], "reserved")
        if candidates[t["name"]]:
            t["similar"] = candidates[t["name"]]
    return {"reservations": reservations, "reused": reused, "slots": board["slots"], "mode": board["mode"]}


def dispatch(db, args, project, board):
    cmd = args.cmd
    if cmd == "event":
        event = db.execute("SELECT * FROM events WHERE id=?", (args.number,)).fetchone()
        require(event, "unknown event")
        return dict(event)
    if cmd == "notify":
        return handoffs.notify(db, args.name, args.number)
    if cmd == "brief":
        return handoffs.brief(db, args.name, coord.metadata(db, args.name))
    if cmd in ("link", "unlink", "accept"):
        return handoffs.change(db, args, send)
    if cmd == "repair":
        # An author can resume only the exact open revision requested by its verifier.
        require(any(c["author"] == args.name and c.get("fix_event") == args.number
                    for c in handoffs.review_work(db, args.name)), "expected a current fix request")
        cmd = "revise"
        args.text = f"Author addressing review #{args.number}"
    if cmd in ("ask", "wake", "answer", "escalate"):
        return peer_questions.command(db, args, send)
    if cmd == "research":
        def take(name, effort, topic):
            reserve = argparse.Namespace(cmd="reserve", name=name, effort=effort, basis=topic)
            return dispatch(db, reserve, project, board)
        return research.run(db, args, board, occupied_count, take, send)
    if cmd == "workspace":
        import workspace
        require(args.action in ("create", "status", "remove"), "expected create, status or remove")
        return workspace.manage(db, project, args.board, args.name, args.action)
    if cmd == "watch":
        return coord.overview(db)
    if cmd == "similar":
        return {"similar": work_claims.similar_jobs(db, args.text, claims(project, args.write))}
    if cmd in ("queue", "wave", "revise", "rework"):
        db.execute("DELETE FROM completion")
    if cmd in ("team", "channel", "context", "review", "pulse", "recover", "finish", "cancel", "rework"):
        return coord.extra(db, args, send)
    if cmd == "ack":
        return controls.acknowledge(db, args.name, args.number, args.text, send)
    if cmd == "start":
        if args.model:
            save_profile(db, "lead", args)
        return {"board": str(args.board), **board, "occupied": occupied_count(db)}
    if cmd == "profile":
        if args.name != "lead":
            require(args.thread and db.execute(
                "SELECT 1 FROM tasks WHERE name=? AND thread=?", (args.name, args.thread)).fetchone(),
                "expected matching bound worker thread")
        save_profile(db, args.name, args)
        return profiles(db, args.name)[args.name]
    if cmd == "configure":
        next_settings = routing(args.mode or board["mode"], args.lead or board["lead"],
                                args.slots if args.slots is not None else current_slots(board))
        db.execute("""UPDATE board SET mode=:mode, lead=:lead,
                      slots=:slots, slot_policy=:slot_policy""", next_settings)
        return next_settings
    if cmd == "wave":
        return reserve_readers(db, args.member, board)
    if cmd == "source":
        controls.guard(db, args.name, cmd)
        result = work_claims.source(db, args.name, args.ref, args.finding)
        coord.touch(db, args.name)
        return result
    if cmd in ("read", "status", "shared"):
        # The cursor and returned rows belong to the same read snapshot.
        cursor = db.execute("SELECT coalesce(max(id),0) FROM events").fetchone()[0]
        if cmd == "shared":
            # Rooms only change the view. Every member can consult the same records.
            needle = work_claims.normalize(args.query or "")
            def matches(item):
                return not needle or any(needle in work_claims.normalize(str(value))
                                         for value in item.values() if value is not None)
            assignments = []
            for row in db.execute("SELECT * FROM tasks ORDER BY rowid"):
                item = task(row)
                brief = {k: item[k] for k in ("name", "state", "scope", "brief", "writes")}
                if matches(brief):
                    assignments.append(brief)
            sources = []
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sources'").fetchone():
                sources = [dict(row) for row in db.execute(
                    "SELECT ref,owner,finding FROM sources ORDER BY rowid DESC") if matches(dict(row))]
            areas = coord.exists(db)
            sql = ("SELECT e.id,e.sender,e.text,a.channel FROM events e LEFT JOIN areas a ON a.event=e.id "
                   "WHERE e.recipient='all' ORDER BY e.id DESC" if areas else
                   "SELECT id,sender,text FROM events WHERE recipient='all' ORDER BY id DESC")
            posts = [{k: row[k] for k in row.keys() if row[k] is not None} for row in db.execute(sql)
                if matches(dict(row))]
            return {"goal": board["goal"], "assignments": assignments, "sources": sources,
                    "announcements": posts, "cursor": cursor}
        if cmd == "read":
            require(args.who == "all" or member(db, args.who), "unknown reader")
            events = coord.events(db, args.who, args.after, args.channel)
            inbox = controls.history(db, None if args.who == "all" else args.who, current=True)
            questions = peer_questions.pending(db, args.who) if not args.channel else []
            return {"events": events, "cursor": cursor,
                    **(handoffs.inbox(db, args.who) if not args.channel else {}),
                    **({"questions": questions} if questions else {}),
                    **({"controls": inbox} if inbox else {})}
        if args.member:
            row = db.execute("SELECT * FROM tasks WHERE name=?", (args.member,)).fetchone()
            require(row, "unknown member")
            tasks = [task(row)]
        else:
            tasks = [task(row) for row in db.execute("SELECT * FROM tasks ORDER BY rowid")]
        inbox = controls.history(db, args.member)
        return {**board, "tasks": tasks, "profiles": profiles(db, args.member),
                **({"team": coord.metadata(db, args.member)} if args.member else {"overview": coord.overview(db)}),
                **({"controls": inbox} if inbox else {}),
                "occupied": occupied_count(db), "cursor": cursor}

    if cmd == "post":
        require(member(db, args.sender), "unknown sender")
        require(args.recipient == "all" or member(db, args.recipient), "unknown recipient")
        result = coord.route_post(db, args, send)
        coord.touch(db, args.sender)
        return result

    if cmd == "queue":
        require(args.name.casefold() not in ("lead", "all", "@panel"), "reserved name")
        paths = claims(project, args.write)
        candidates = work_claims.similar_jobs(db, args.text, paths)
        key = work_claims.brief_key(args.text, paths)
        scope = work_claims.normalize(args.scope) if args.scope else None
        match = work_claims.matching_job(db, board["mode"], scope, key)
        if match:
            raise ValueError(f"duplicate {match['match']} already assigned to {match['owner']}")
        db.execute("INSERT INTO tasks(name,brief,writes,scope,brief_key) VALUES(?,?,?,?,?)",
                   (args.name, args.text, json.dumps(args.write), scope, key))

    row = db.execute("SELECT * FROM tasks WHERE name=?", (args.name,)).fetchone()
    require(row, "unknown task")
    item = task(row)
    state, thread = item["state"], item["thread"]
    if cmd in ("report", "revise", "close"):
        controls.guard(db, args.name, cmd)
    if cmd == "queue":
        if args.role or args.parent or args.channel:
            item["team"] = coord.team(db, args)
        if candidates:
            item["similar"] = candidates
        return item
    coord.before_transition(db, args.name, cmd)
    if cmd == "reserve":
        require(state == "queued", "expected queued task")
        match = work_claims.matching_job(db, board["mode"], item["scope"], row["brief_key"], args.name)
        if match:
            raise ValueError(f"duplicate {match['match']} already assigned to {match['owner']}")
        require_room(db, board, 1)
        wanted = claims(project, item["writes"])
        if wanted:
            active = db.execute("SELECT name,writes FROM tasks WHERE state IN (?,?)", ACTIVE)
            for other in active:
                held = claims(project, json.loads(other["writes"]))
                if any(a.is_relative_to(b) or b.is_relative_to(a) for a in wanted for b in held):
                    raise ValueError(f"write overlap with {other['name']}")
        item.update(state="reserved", requested_effort=args.effort, basis=args.basis,
                    mode_at_reservation=board["mode"], lead_at_reservation=board["lead"])
    elif cmd == "bind":
        require(state in ACTIVE and thread is None, "expected unbound active task")
        item["thread"] = args.thread
        if args.model:
            save_profile(db, args.name, args)
    elif cmd == "unreserve":
        require(state == "reserved" and thread is None, "expected unbound reservation")
        item["state"] = "queued"
        item.update(dict.fromkeys(DECISION_FIELDS))
    elif cmd == "report":
        require(state == "reserved", "expected reserved task")
        require(coord.metadata(db, args.name).get("phase") != "quota", "resolve quota before reporting")
        handoffs.ensure_received(db, args.name)
        number = send(db, cmd, args.name, coord.metadata(db, args.name)["parent"], args.text)["id"]
        notices = []
        for verifier, in db.execute("SELECT verifier FROM reviews WHERE author=? AND status='pending'", (args.name,)):
            notice = send(db, "check", args.name, verifier, f"Verify report #{number}")
            notices.extend(handoffs.offer(db, notice["id"], args.name, verifier, args.name, number))
        notices.extend(handoffs.delivery(db, args.name, send, args.name))
        item["state"] = "reported"
    elif cmd == "revise":
        require(state == "reported" and thread is not None, "expected bound reported task")
        handoffs.invalidate(db, args.name, send)
        send(db, cmd, args.name if args.cmd == "repair" else "lead", args.name, args.text)
        item["state"] = "reserved"
    elif cmd == "close":
        require(state in ACTIVE and thread == args.thread, "expected matching active thread")
        peer_questions.detach(db, args.name, send)
        item.update(state="closed", reason=args.text)
    if cmd in ("report", "unreserve", "close"):
        db.execute("DELETE FROM sources WHERE owner=? AND finding IS NULL", (args.name,))
    if cmd != "bind" or not coord.metadata(db, args.name).get("phase") in ("working", "waiting", "blocked", "quota", "reported"):
        phase = "working" if cmd in ("bind", "revise") else item["state"]
        coord.pulse(db, args.name, phase, getattr(args, "text", ""))
    db.execute("""UPDATE tasks SET state=:state,thread=:thread,reason=:reason,
               requested_effort=:requested_effort,mode_at_reservation=:mode_at_reservation,
               lead_at_reservation=:lead_at_reservation,basis=:basis WHERE name=:name""", item)
    if cmd == "bind":
        research.record_bind(db)
    if cmd == "report":
        item["report_id"] = number
        item["notify"] = notices
        item["keep_open_for"] = handoffs.brief(db, args.name, coord.metadata(db, args.name))["keep_open_for"]
    return with_spawn_args(item) if cmd == "reserve" else item


def run(args):
    project = Path.cwd().resolve()
    path = board_path(project, args.board)
    origin = (str(project), str(path))
    deadline = time.monotonic() + getattr(args, "wait", 0)
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        if args.cmd == "new":
            settings = routing(args.mode, args.lead, args.slots)
            with db:
                db.executescript(SCHEMA)
                add_routing(db)
                work_claims.ensure_schema(db)
                coord.ensure_schema(db)
                db.execute("""INSERT INTO board(project,path,goal,slots,mode,lead,slot_policy)
                              VALUES(?,?,?,?,?,?,?)""",
                           (*origin, args.goal, settings["slots"], args.mode, args.lead,
                            settings["slot_policy"]))
                if getattr(args, "model", None):
                    save_profile(db, "lead", args)
            return {"board": str(path), **settings}

        while True:
            if args.cmd == "read" and args.wait:
                # A busy database must not add a full lock timeout to the last poll.
                ms = max(0, min(5000, int((deadline - time.monotonic()) * 1000)))
                db.execute(f"PRAGMA busy_timeout={ms}")
            with db:
                # Serialize every check and mutation, including any associated message.
                reading = args.cmd in ("status", "read", "shared", "watch", "context", "similar", "brief", "event") or (args.cmd == "start" and not args.model)
                reading = reading or (args.cmd == "research" and not any((args.plan, args.take, args.hold, args.resume)))
                db.execute("BEGIN" if reading else "BEGIN IMMEDIATE")
                row = db.execute("SELECT * FROM board WHERE project=? AND path=?", origin).fetchone()
                require(row, "board origin mismatch")
                if "mode" not in row.keys() and not reading:
                    add_routing(db)
                if "slot_policy" not in row.keys() and not reading:
                    db.execute("ALTER TABLE board ADD COLUMN slot_policy TEXT")
                if not reading:
                    work_claims.ensure_schema(db)
                    coord.ensure_schema(db)
                config = dict(row)
                board = {"goal": row["goal"],
                         **routing(config.get("mode", DEFAULT_MODE), config.get("lead", DEFAULT_LEAD),
                                   current_slots(config))}
                result = dispatch(db, args, project, board)
                remaining = deadline - time.monotonic()
                if (args.cmd != "read" or result["events"] or remaining <= 0 or
                        any(q["recipient"] == args.who for q in result.get("questions", [])) or
                        any(r["status"] in ("pending", "forwarded") for r in result.get("controls", []))):
                    # Only build a roster once per returned inbox, in its read snapshot.
                    if args.cmd == "read" and args.who in ("all", "lead"):
                        alerts = coord.overview(db)["alerts"]
                        if alerts:
                            result["alerts"] = alerts
                    return result
            time.sleep(min(0.1, remaining))


def start_run(args):
    """Only the coordinator enters here. Workers and lower-level CLI calls stay headless."""
    if args.board is None:
        args.cmd = "new"
        args.mode = args.mode or DEFAULT_MODE
        args.lead = args.lead or DEFAULT_LEAD
        args.slots = args.slots or "auto"
    result = run(args)

    result["panel"] = None
    if not args.no_panel:
        # The board has already committed. A missing viewer must never cause a second run.
        try:
            import panel
            result["panel"] = panel.ensure_panel(Path(result["board"]))
        except Exception as error:
            result["panel_error"] = f"Viewer unavailable ({type(error).__name__}). Continue on this board."
    return result


if __name__ == "__main__":
    try:
        command = arguments()
        print(json.dumps(start_run(command) if command.cmd == "start" else run(command)))
    except (ValueError, OSError, sqlite3.Error, RuntimeError, OverflowError) as error:
        print(json.dumps({"error": str(error)}))
        raise SystemExit(1)
