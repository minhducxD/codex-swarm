"""Board coordination. All writes run within board.run's immediate transaction."""
import json
import re
import time

import controls
import handoffs
import peer_questions
import research


def check(ok, message):
    if not ok:
        raise ValueError(message)


def exists(db, table="crew"):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()


def ensure_schema(db):
    if exists(db):
        return
    # Do not call executescript here. That would commit the caller's reservations.
    for statement in (
        """CREATE TABLE crew(name TEXT PRIMARY KEY, parent TEXT DEFAULT 'lead', role TEXT DEFAULT 'worker',
             channel TEXT DEFAULT 'main', phase TEXT, note TEXT DEFAULT '', updated INTEGER, dependency TEXT)""",
        "CREATE INDEX crew_parent ON crew(parent)",
        "CREATE TABLE channels(name TEXT PRIMARY KEY, topic TEXT, archived INTEGER DEFAULT 0)",
        "CREATE TABLE subscriptions(channel TEXT, name TEXT, since INTEGER, PRIMARY KEY(channel,name))",
        "CREATE TABLE areas(event INTEGER PRIMARY KEY, channel TEXT)",
        "CREATE INDEX area_channel ON areas(channel,event)",
        """CREATE TABLE reviews(author TEXT, verifier TEXT, status TEXT, evidence TEXT,
            PRIMARY KEY(author,verifier))""",
        "CREATE TABLE completion(id INTEGER PRIMARY KEY, summary TEXT)",
        "CREATE TABLE recovery(id INTEGER PRIMARY KEY, name TEXT, old_model TEXT, action TEXT, note TEXT)",
    ):
        db.execute(statement)


def arguments(commands, efforts):
    def parser(name, fields, help_text):
        p = commands.add_parser(name, help=help_text, allow_abbrev=False)
        for field in fields.split():
            p.add_argument(field)
        return p
    parser("watch", "", "Current stall, quota, review and work signals")
    parser("context", "name", "Compact handoff including recent results, findings and decisions")
    parser("finish", "text", "Record verified completion after workers close and reviews pass")
    parser("similar", "text", "Find potential overlap before queueing").add_argument("--write", action="append", default=[])
    p = parser("pulse", "name phase text", "Declare progress, dependency or quota exhaustion")
    p.add_argument("--on", dest="dependency", metavar="MEMBER")
    p = parser("recover", "name action text", "Record a confirmed host retry, switch or ended thread")
    p.add_argument("--thread", required=True)
    p.add_argument("--model")
    p.add_argument("--effort", choices=efforts)
    p.add_argument("--ended", action="store_true")
    parser("review", "verifier author verdict text", "Assign, transfer or withdraw a check, or record pass/fix")
    p = parser("channel", "action channel", "Create, join, leave or archive a channel")
    p.add_argument("--topic")
    p.add_argument("--member", action="append", default=[])
    parser("workspace", "name action", "Create, inspect or remove a worker's isolated copy")
    parser("cancel", "name text", "Retire a queued assignment with a reason")
    p = parser("rework", "name text", "Requeue a closed assignment after failed verification")
    p.add_argument("--resume-stopped", action="store_true", help="Only after explicit permission to resume")
    team_args(parser("team", "name", "Set assignment role, primary channel and parent before work"))


def team_args(p):
    p.add_argument("--parent", help="Owning captain or lead")
    p.add_argument("--role", choices=("captain", "worker", "verifier", "integrator"))
    p.add_argument("--channel", help="Primary channel for group posts")


def worker(db, name):
    row = db.execute("SELECT * FROM tasks WHERE name=?", (name,)).fetchone()
    check(row, "unknown worker")
    return row


def metadata(db, name):
    item = db.execute("SELECT * FROM crew WHERE name=?", (name,)).fetchone() if exists(db) else None
    return dict(item) if item else {"name": name, "parent": "lead", "role": "worker", "channel": "main"}


def pulse(db, name, phase, note="", dependency=None):
    db.execute("""INSERT INTO crew(name,phase,note,updated,dependency) VALUES(?,?,?,?,?)
        ON CONFLICT(name) DO UPDATE SET phase=excluded.phase, note=excluded.note,
        updated=excluded.updated, dependency=excluded.dependency""",
        (name, phase, note[:500], int(time.time()), dependency))


def touch(db, name):
    db.execute("UPDATE crew SET updated=? WHERE name=? AND phase='working'", (int(time.time()), name))


def last_id(db):
    return db.execute("SELECT coalesce(max(id),0) FROM events").fetchone()[0]


def channel_active(db, channel):
    return channel == "main" or (exists(db) and db.execute(
        "SELECT 1 FROM channels WHERE name=? AND NOT archived", (channel,)).fetchone())


def subscribe(db, name, channel):
    check(channel_active(db, channel), "unknown or archived channel")
    if channel != "main":
        db.execute("INSERT OR IGNORE INTO subscriptions VALUES(?,?,?)", (channel, name, last_id(db)))


def channel_command(db, args):
    area = args.channel
    check(re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", area) and area != "main", "choose a short channel other than main")
    check(args.action in ("create", "join", "leave", "archive"), "expected create, join, leave or archive")
    if args.action == "create":
        db.execute("INSERT INTO channels(name,topic) VALUES(?,?)", (area, args.topic or area))
    else:
        check(channel_active(db, area), "unknown or archived channel")
    if args.action == "archive":
        check(not args.member, "archive applies to the channel")
        db.execute("UPDATE channels SET archived=1 WHERE name=?", (area,))
        db.execute("UPDATE crew SET channel='main' WHERE channel=?", (area,))
    else:
        check(args.action == "create" or args.member, "specify --member")
        for name in args.member:
            worker(db, name)
            if args.action == "leave":
                db.execute("DELETE FROM subscriptions WHERE channel=? AND name=?", (area, name))
                db.execute("UPDATE crew SET channel='main' WHERE name=? AND channel=?", (name, area))
            else:
                subscribe(db, name, area)
    return {"channel": area, "action": args.action, "members": args.member}


def team(db, args):
    name = args.name
    task = worker(db, name)
    check(task["state"] == "queued" or (task["state"] == "reserved" and not task["thread"]),
          "set the team before binding")
    old = metadata(db, name)
    parent, role = args.parent or old["parent"], args.role or old["role"]
    if role == "verifier":
        check(not json.loads(task["writes"]) and parent == "lead", "verifiers are independent and read-only")
    if parent != "lead":
        check(role != "verifier" and worker(db, parent)["state"] == "reserved" and
              metadata(db, parent)["role"] == "captain", "parent must be an active captain")
        ancestor = parent
        visited = {name}
        while ancestor != "lead":
            check(ancestor not in visited, "cyclic delegation")
            visited.add(ancestor)
            ancestor = metadata(db, ancestor)["parent"]
    if role != "captain":
        check(not children(db, name), "captain has unfinished helpers")
    if role != "verifier":
        check(not db.execute("SELECT 1 FROM reviews WHERE verifier=?", (name,)).fetchone(), "assigned verifier")
    if role == "verifier":
        check(not db.execute("SELECT 1 FROM reviews WHERE author=?", (name,)).fetchone(), "assigned author")
    area = args.channel or (metadata(db, parent)["channel"] if args.parent else old["channel"])
    subscribe(db, name, area)
    db.execute("""INSERT INTO crew(name,parent,role,channel,updated) VALUES(?,?,?,?,?)
       ON CONFLICT(name) DO UPDATE SET parent=excluded.parent,role=excluded.role,channel=excluded.channel""",
       (name, parent, role, area, int(time.time())))
    handoffs.validate_graph(db)
    return metadata(db, name)


def children(db, name):
    return [row[0] for row in db.execute("""SELECT t.name FROM tasks t JOIN crew c ON t.name=c.name
         WHERE c.parent=? AND t.state!='closed'""", (name,))]


def before_transition(db, name, cmd):
    if cmd in ("close", "report", "unreserve", "cancel"):
        check(not children(db, name), "resolve or reassign unfinished helpers first")
    if cmd in ("report", "cancel"):
        check(not db.execute("SELECT 1 FROM reviews WHERE verifier=? AND status!='pass'", (name,)).fetchone(),
              "complete or reassign outstanding verification first")
    if cmd == "cancel":
        check(not db.execute("SELECT 1 FROM reviews WHERE author=?", (name,)).fetchone(), "assigned review")
    if cmd == "revise":
        db.execute("UPDATE reviews SET status='pending', evidence='' WHERE author=?", (name,))
    if cmd == "reserve":
        owner = metadata(db, name)["parent"]
        check(owner == "lead" or worker(db, owner)["state"] == "reserved", "needs an active captain")


def route_post(db, args, send):
    area = args.channel or "main"
    if area == "main":
        return send(db, "post", args.sender, args.recipient, args.text)
    check(channel_active(db, area), "unknown or archived channel")
    check(args.sender == "lead" or db.execute("SELECT 1 FROM subscriptions WHERE name=? AND channel=?",
          (args.sender, area)).fetchone(), "sender must join the channel")
    result = send(db, "post", args.sender, args.recipient, args.text)
    db.execute("INSERT INTO areas VALUES(?,?)", (result["id"], area))
    return {**result, "channel": area}


def events(db, who, after, channel=None):
    # Main broadcasts are universal. A direct message always reaches its addressee.
    # Explicit history and read all are public. A channel is a routing aid, not an ACL.
    if not exists(db):
        check(channel in (None, "main"), "unknown channel")
        return [dict(r) for r in db.execute("""SELECT * FROM events WHERE id>?
                AND (?='all' OR recipient IN (?, 'all')) ORDER BY id""", (after, who, who))]
    if channel and channel != "main":
        check(db.execute("SELECT 1 FROM channels WHERE name=?", (channel,)).fetchone(), "unknown channel")
    rows = db.execute("""SELECT e.*, a.channel FROM events e LEFT JOIN areas a ON a.event=e.id
        LEFT JOIN subscriptions s ON s.channel=a.channel AND s.name=:who
        WHERE e.id>:after AND (:channel IS NULL OR coalesce(a.channel,'main')=:channel)
        AND (:who='all' OR e.recipient=:who OR (e.recipient='all' AND
          (a.channel IS NULL OR :who='lead' OR :channel IS NOT NULL OR e.id>s.since)))
        ORDER BY e.id""", {"who": who, "after": after, "channel": channel})
    return [{k: r[k] for k in r.keys() if r[k] is not None} for r in rows]


def review(db, args, send):
    v, a, verdict = args.verifier, args.author, args.verdict
    check(v != a and metadata(db, v)["role"] == "verifier" and metadata(db, a)["role"] != "verifier",
          "use a separate verifier and author")
    verifier, author = worker(db, v), worker(db, a)
    check(verdict in ("assign", "pass", "fix", "transfer", "withdraw"), "invalid review action")
    if verdict == "assign":
        check(verifier["state"] in ("queued", "reserved"), "verifier unavailable")
        check(author["state"] != "closed", "assign before closing")
        handoffs.invalidate(db, a, send)
        db.execute("INSERT INTO reviews VALUES(?,?,'pending',?)", (a, v, args.text))
        return send(db, "review", "lead", v, f"Check {a} · {args.text}")
    row = db.execute("SELECT * FROM reviews WHERE author=? AND verifier=?", (a, v)).fetchone()
    check(row, "assign review first")
    if verdict == "withdraw":
        started = db.execute("""SELECT 1 FROM events WHERE (kind='revise' AND recipient=?)
                              OR (kind='report' AND sender=?)""", (a, a)).fetchone()
        check(not started and author["state"] == "queued" and not author["thread"] and row["status"] == "pending",
              "withdraw only an unstarted check on queued work")
        db.execute("DELETE FROM reviews WHERE author=? AND verifier=?", (a, v))
        return send(db, "withdraw", "lead", v, f"Withdraw check on {a} · {args.text}")
    if verdict == "transfer":
        new = args.text
        check(new != v and row["status"] != "pass" and metadata(db, new)["role"] == "verifier"
              and worker(db, new)["state"] in ("queued", "reserved"), "need a replacement verifier")
        db.execute("UPDATE reviews SET verifier=? WHERE author=? AND verifier=?", (new, a, v))
        return send(db, "review", "lead", new, f"Take over verification of {a} from {v} · {row['evidence']}")
    controls.guard(db, v, "review")
    check(verifier["state"] == "reserved" and metadata(db, v).get("phase") != "quota"
          and author["state"] in ("reported", "closed"),
          "wait for the author report and active verifier")
    check(row["status"] == "pending", "review already decided, revise the work first")
    if verdict == "pass" and author["state"] == "closed":
        latest = db.execute("""SELECT kind FROM events WHERE (sender=? AND kind='report')
                            OR (recipient=? AND kind='revise') ORDER BY id DESC LIMIT 1""", (a, a)).fetchone()
        check(latest and latest[0] == "report", "missing author report, request a fix")
    db.execute("UPDATE reviews SET status=?,evidence=? WHERE author=? AND verifier=?", (verdict, args.text, a, v))
    touch(db, v)
    event = send(db, "review", v, a, f"{verdict} · {args.text}")
    send(db, "review", v, "lead", f"{a} · {verdict} · see #{event['id']}")
    if verdict == "pass":
        notices = handoffs.delivery(db, a, send, v)
    else:
        notices = handoffs.offer(db, event["id"], v, a, a, handoffs.report_id(db, a))
    return {**event, "status": verdict, "notify": notices}


def recover(db, args, send):
    name = args.name
    task = worker(db, name)
    check(task["state"] == "reserved" and task["thread"] == args.thread, "need the matching reserved thread")
    check(metadata(db, name).get("phase") == "quota", "flag quota first")
    controls.guard(db, name, "recover")
    check(args.action in ("retry", "switch", "replace"), "expected retry, switch or replace")
    check(args.ended == (args.action == "replace"), "only replace a confirmed ended thread with --ended")
    check((args.action == "switch") == bool(args.model) and (args.model or not args.effort),
          "provide a confirmed --model only for switch")
    old = db.execute("SELECT model FROM member_profiles WHERE member=?", (name,)).fetchone() if exists(db, "member_profiles") else None
    if args.action == "replace":
        check(not children(db, name), "resolve helpers first")
        check(not controls.history(db, name, current=True), "resolve pending requests before replacing")
        peer_questions.detach(db, name, send)
        db.execute("UPDATE tasks SET thread=NULL WHERE name=?", (name,))
        if exists(db, "member_profiles"):
            db.execute("DELETE FROM member_profiles WHERE member=?", (name,))
    elif args.action == "switch":
        check(len(args.model) <= 160 and args.model.isprintable(), "invalid model")
        if not exists(db, "member_profiles"):
            db.execute("CREATE TABLE member_profiles(member TEXT PRIMARY KEY,model TEXT,effort TEXT,source TEXT)")
        db.execute("INSERT OR REPLACE INTO member_profiles VALUES(?,?,?,'thread')", (name, args.model, args.effort))
    event = send(db, "recovery", "lead", name, f"{args.action} · {args.text}")
    db.execute("INSERT INTO recovery VALUES(?,?,?,?,?)",
               (event["id"], name, old[0] if old else None, args.action, args.text))
    pulse(db, name, "reserved" if args.ended else "working", args.text)
    return {**event, "action": args.action, "needs_bind": args.ended}


def handoff(db, name):
    task = worker(db, name)
    joins = filter_area = ""
    if exists(db):
        joins = """LEFT JOIN areas a ON a.event=e.id
                   LEFT JOIN subscriptions s ON s.channel=a.channel AND s.name=:who"""
        filter_area = "AND (a.channel IS NULL OR e.id>s.since)"
    posts = db.execute(f"""SELECT e.id,kind,sender,recipient,substr(text,1,480) AS text FROM events e {joins}
            WHERE sender=:who OR recipient=:who OR (recipient='all' AND kind!='request' {filter_area})
            ORDER BY e.id DESC LIMIT 12""", {"who": name}).fetchall()
    sources = db.execute("""SELECT substr(ref,1,250) AS ref,substr(finding,1,400) AS finding
             FROM sources WHERE owner=? ORDER BY rowid DESC LIMIT 8""", (name,)).fetchall() if exists(db, "sources") else []
    return {"name": name, "goal": db.execute("SELECT goal FROM board").fetchone()[0],
            "brief": task["brief"], "writes": json.loads(task["writes"]),
            "state": task["state"], "team": metadata(db, name),
            "recent": [dict(row) for row in reversed(posts)], "sources": [dict(s) for s in sources],
            "controls": controls.history(db, name, current=True),
            "can_follow_up": task["state"] in ("reserved", "reported") and bool(task["thread"]),
            "snapshot_id": last_id(db)}


def overview(db, now=None):
    """Read-only signals. The lead must reconcile the actual host before intervening."""
    now = int(time.time()) if now is None else now
    modern = exists(db)
    staff = {r["name"]: dict(r) for r in db.execute("SELECT * FROM crew")} if modern else {}
    channels = {}
    reviews = []
    if modern:
        channels = {r["name"]: {**dict(r), "members": []} for r in
                    db.execute("SELECT name,topic FROM channels WHERE NOT archived ORDER BY name")}
        for r in db.execute("SELECT channel,name FROM subscriptions ORDER BY name"):
            if r["channel"] in channels:
                channels[r["channel"]]["members"].append(r["name"])
        reviews = [dict(r) for r in db.execute("SELECT * FROM reviews ORDER BY author,verifier")]
    alerts, members = [], {}
    counts = dict(queued=0, reserved=0, reported=0, closed=0)
    running, idle, paused, waiting_for = [], [], set(), {}
    def alert(kind, who, detail, action):
        alerts.append(dict(kind=kind, member=who, detail=detail, action=action))
    for req in controls.history(db, current=True):
        if req["action"] in ("pause", "stop"):
            paused.add(req["member"])
        if req["status"] in ("pending", "forwarded"):
            alert("request", req["recipient"], f"Pending {req['action']} #{req['id']}", "Read the inbox and acknowledge")
    for task in db.execute("SELECT name,state,thread IS NOT NULL AS bound FROM tasks ORDER BY rowid"):
        name, state = task["name"], task["state"]
        counts[state] += 1
        info = staff.get(name) or {"parent": "lead", "role": "worker", "channel": "main", "note": "", "updated": None}
        info.pop("name", None)
        members[name] = info
        if state != "reserved":
            info["phase"] = state
            continue
        phase = info.get("phase") or ("working" if task["bound"] else "reserved")
        if name in paused:
            phase = "paused"
        info["phase"] = phase
        if phase == "quota":
            alert("quota", name, info["note"], "Check host quota and reuse context before resuming")
        if phase in ("waiting", "blocked"):
            idle.append(name)
            target = info.get("dependency")
            if target:
                waiting_for[name] = target
            if phase == "blocked":
                alert("blocked", name, info["note"], "Resolve the blocker or reassign")
        elif phase in ("working", "reserved"):
            running.append(name)
            if info.get("updated") and now - info["updated"] >= 180:
                detail = "No update for at least 3 minutes" if task["bound"] else "Reservation has no thread"
                alert("check", name, detail, "Check the host before intervening")
    # Each member declares at most one blocking dependency. Visit each chain once.
    seen = set()
    for who in waiting_for:
        chain = {}
        node = who
        while node in waiting_for and node not in seen:
            chain[node] = len(chain)
            seen.add(node)
            node = waiting_for[node]
        if node in chain:
            cycle = list(chain)[chain[node]:]
            alert("cycle", cycle[0], " → ".join(cycle + [node]), "Break the dependency or request a partial result")
    for who, target in waiting_for.items():
        if target in members and members[target]["phase"] in ("reported", "closed"):
            alert("handoff", who, f"{target} has returned", "Read the report and notify the waiting worker")
    if idle and not running:
        alert("stall", "lead", "No worker reports active progress. Waiting on " + ", ".join(idle[:5]),
              "Check host state and direct the next step by name")
    elif not running and counts["queued"]:
        alert("queue", "lead", "Queued work has no active runner", "Check capacity and dispatch ready work")
    for review_item in reviews:
        if review_item["status"] != "pass" and members[review_item["verifier"]]["phase"] in ("reported", "closed"):
            alert("transfer", review_item["verifier"], "Verifier unavailable for " + review_item["author"],
                  "Transfer the outstanding review to an independent verifier")
        if review_item["status"] == "fix":
            alert("fix", review_item["author"], review_item["evidence"][:300], "Revise and recheck")
        elif review_item["status"] == "pending" and members[review_item["author"]]["phase"] in ("reported","closed"):
            alert("review", review_item["verifier"], "Ready to verify " + review_item["author"], "Check independent evidence")
    if counts["reported"] and not running:
        alert("reports", "lead", f"{counts['reported']} report(s) ready", "Verify, follow up or close")
    if exists(db, "workspaces"):
        import workspace
        for name in workspace.paths(db):
            if name in members:
                members[name]["workspace"] = "isolated"
    alerts.extend(peer_questions.alerts(db, now))
    links = handoffs.rows(db)
    active = [m for m in members.values() if m.get("phase") != "closed"]
    if len(active) >= 6 and not any(m["role"] == "captain" for m in active):
        alert("coordination", "lead", "One lead owns a large team",
              "Delegate shared decisions to an area captain when workers depend on one another")
    if len(active) >= 3 and not any(m["role"] == "integrator" for m in active):
        alert("integration", "lead", "No integration owner recorded",
              "For a combined deliverable, assign an integrator or identify an existing owner")
    for link in links:
        sender, receiver = link["author"], link["recipient"]
        if link["status"] == "accepted":
            continue
        if members[receiver]["phase"] == "closed":
            alert("handoff", "lead", f"{receiver} closed before accepting {sender}",
                  "Check the interruption and transfer the outstanding input")
        elif link["status"] == "ready" and members[receiver]["phase"] not in ("paused", "quota"):
            alert("handoff", receiver, f"Ready from {sender} · #{link['event']}",
                  "Inspect the numbered report and accept with evidence")
        elif members[sender]["phase"] == "closed" and not handoffs.report_id(db, sender):
            alert("handoff", "lead", f"{sender} closed without a report for {receiver}",
                  "Reassign the missing input")
    stats = research.metrics(db)
    if stats.get("hold"):
        alert("rate_limit", "lead", stats["hold"], "Recheck capacity before resuming bulk dispatch")
    elif stats.get("research_ready"):
        config = db.execute("SELECT * FROM board").fetchone()
        room = config["slots"]
        if config["mode"] == "ultra" and (room is None or counts["reserved"] + counts["reported"] < room):
            alert("refill", "lead", f"{stats['research_ready']} research assignments queued",
                  "Check native capacity and take the next distinct assignments")
    done = db.execute("SELECT summary FROM completion WHERE id=1").fetchone() if modern else None
    return {"counts": counts, "staffing": stats, "channels": list(channels.values()), "members": members, "alerts": alerts,
            "reviews": reviews, "handoffs": links, "finished": bool(done), "summary": done[0] if done else ""}


def extra(db, args, send):
    cmd = args.cmd
    if cmd == "team":
        return team(db, args)
    if cmd == "channel":
        return channel_command(db, args)
    if cmd == "context":
        return handoff(db, args.name)
    if cmd == "review":
        return review(db, args, send)
    if cmd == "pulse":
        check(worker(db, args.name)["state"] == "reserved", "pulse needs an active worker")
        check(args.phase in ("working", "waiting", "blocked", "quota"), "expected working, waiting, blocked or quota")
        if args.dependency:
            check(args.phase in ("waiting", "blocked") and args.dependency != args.name, "invalid dependency")
            if args.dependency != "lead":
                worker(db, args.dependency)
        check(metadata(db, args.name).get("phase") != "quota", "use recover after a quota failure")
        if args.phase == "quota" and exists(db, "research_jobs"):
            if db.execute("SELECT 1 FROM research_jobs WHERE member=?", (args.name,)).fetchone():
                research.set_hold(db, "Quota signal from " + args.name + " · " + args.text, send)
        pulse(db, args.name, args.phase, args.text, args.dependency)
        return send(db, "pulse", args.name, metadata(db, args.name)["parent"], f"{args.phase} · {args.text}")
    if cmd == "recover":
        return recover(db, args, send)
    if cmd == "cancel":
        check(worker(db, args.name)["state"] == "queued", "cancel only queued work")
        before_transition(db, args.name, cmd)
        controls.guard(db, args.name, "close")
        db.execute("UPDATE tasks SET state='closed',reason=?,scope=NULL,brief_key=NULL WHERE name=?", (args.text, args.name))
        return send(db, "cancel", "lead", args.name, args.text)
    if cmd == "rework":
        check(worker(db, args.name)["state"] == "closed" and db.execute(
            "SELECT 1 FROM reviews WHERE author=? AND status='fix'", (args.name,)).fetchone(),
            "only reopen closed work after failed verification")
        if controls.exists(db):
            last = db.execute("""SELECT action FROM panel_requests WHERE member=?
                       AND action IN ('pause','resume','stop') ORDER BY id DESC LIMIT 1""", (args.name,)).fetchone()
            check(not last or last[0] == "resume" or args.resume_stopped,
                  "obtain explicit permission before re-opening a stopped or paused assignment")
        handoffs.invalidate(db, args.name, send)
        db.execute("UPDATE reviews SET status='pending',evidence='' WHERE author=?", (args.name,))
        db.execute("UPDATE tasks SET state='queued',thread=NULL,reason=NULL WHERE name=?", (args.name,))
        if exists(db, "research_jobs"):
            # A newly scoped repair requires deliberate dispatch, never the bulk queue.
            db.execute("DELETE FROM research_jobs WHERE member=?", (args.name,))
        db.execute("UPDATE crew SET parent='lead' WHERE name=?", (args.name,))
        if exists(db, "member_profiles"):
            db.execute("DELETE FROM member_profiles WHERE member=?", (args.name,))
        pulse(db, args.name, "queued", args.text)
        return send(db, "revise", "lead", args.name, args.text)
    if cmd == "finish":
        check(not db.execute("SELECT 1 FROM tasks WHERE state!='closed'").fetchone(), "resolve all assignments first")
        check(all(link["status"] == "accepted" for link in handoffs.rows(db)), "unresolved handoff")
        check(not peer_questions.pending(db), "unresolved peer question")
        check(not db.execute("SELECT 1 FROM reviews WHERE status!='pass'").fetchone(), "unresolved verification")
        check(not controls.history(db, current=True), "resolve outstanding requests first")
        if exists(db, "research_hold"):
            db.execute("DELETE FROM research_hold")
        db.execute("INSERT OR REPLACE INTO completion VALUES(1,?)", (args.text,))
        return send(db, "finish", "lead", "all", args.text)
    raise ValueError("unknown operation")
