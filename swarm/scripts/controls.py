"""Local member requests. Caller holds the board transaction, never starts a model."""

import re
import time

FLOW = ("pause", "resume", "stop")
FIELDS = "id,member,recipient,action,text,status,reply,created"
TABLE = """CREATE TABLE IF NOT EXISTS panel_requests(
    id INTEGER PRIMARY KEY, nonce TEXT NOT NULL UNIQUE, member TEXT NOT NULL,
    recipient TEXT NOT NULL, action TEXT NOT NULL, text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending', reply TEXT, created INTEGER NOT NULL)"""


def validate(payload):
    if (type(payload) is not dict or set(payload) != {"member", "action", "text", "nonce", "version"}
            or any(type(payload[k]) is not str for k in ("member", "action", "text", "nonce"))
            or type(payload["version"]) is not int or payload["version"] < 0
            or not re.fullmatch("[0-9a-f]{32}", payload["nonce"])
            or not payload["member"].strip()):
        raise ValueError("invalid request")
    action, text = payload["action"], payload["text"]
    if action in ("message", "followup"):
        if (not text.strip() or len(text) > 2000 or
                any(not ch.isprintable() and ch not in "\n\r\t" for ch in text)):
            raise ValueError("invalid message")
    elif action not in FLOW or text:
        raise ValueError("invalid action")
    payload["member"].encode("utf-8", "strict")


def exists(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='panel_requests'").fetchone()


def history(db, member=None, *, current=False):
    if not exists(db):
        return []
    # A follow-up belongs to the closed member's history and to the lead's inbox.
    filters, args = [], []
    if member is not None:
        filters.append("recipient=?")
        args.append(member)
    if current:
        filters.append("""(status IN ('pending','forwarded') OR (action IN ('pause','stop')
            AND member=recipient AND status='acknowledged' AND id IN (
                SELECT max(id) FROM panel_requests
                WHERE action IN ('pause','resume','stop') GROUP BY member)))""")
    condition = " WHERE " + " AND ".join(filters) if filters else ""
    return [dict(row) for row in db.execute(f"SELECT {FIELDS} FROM panel_requests" + condition +
                                             " ORDER BY id", args)]


def submit(db, payload, send):
    """One event per button press. Old tabs and network retries cannot repeat a change."""
    member, action, text, nonce = (payload[k] for k in ("member", "action", "text", "nonce"))
    db.execute(TABLE)
    prior = db.execute("SELECT * FROM panel_requests WHERE nonce=?", (nonce,)).fetchone()
    if prior:
        if (prior["member"], prior["action"], prior["text"]) != (member, action, text):
            raise ValueError("request key already in use")
        return {"id": prior["id"], "status": prior["status"]}
    target = db.execute("SELECT state,thread FROM tasks WHERE name=?", (member,)).fetchone()
    if not target and member != "lead":
        raise ValueError("unknown member")
    closed = bool(target and target["state"] == "closed")
    if closed != (action == "followup"):
        raise ValueError("member state changed")
    if action in FLOW and (not target or not target["thread"]):
        raise ValueError("needs an open worker")
    latest = db.execute("SELECT coalesce(max(id),0) FROM panel_requests WHERE member=?", (member,)).fetchone()[0]
    if latest != payload["version"]:
        raise ValueError("stale request")
    flow = db.execute("""SELECT action,status FROM panel_requests WHERE member=?
                         AND action IN ('pause','resume','stop') ORDER BY id DESC LIMIT 1""",
                      (member,)).fetchone()
    previous = flow[0] if flow and flow[1] in ("pending", "acknowledged") else None
    if not closed and (previous == "stop" or (action == "resume" and previous != "pause") or
                       (action == "pause" and previous == "pause")):
        raise ValueError("invalid transition")
    # Pause/resume replace any earlier outstanding hold. Stopping cancels other queued work.
    if action in FLOW:
        db.execute("""UPDATE panel_requests SET status='superseded' WHERE member=? AND status='pending'
                      AND (?='stop' OR action IN ('pause','resume'))""", (member, action))
    recipient = "lead" if closed else member
    label = "Follow-up for " + member if closed else action.capitalize()
    event = send(db, "request", "@panel", recipient, label + (" · " + text if text else ""))
    db.execute("""INSERT INTO panel_requests(id,nonce,member,recipient,action,text,created)
                  VALUES(?,?,?,?,?,?,?)""", (event["id"], nonce, member, recipient, action, text, int(time.time())))
    return {**event, "status": "pending"}


def acknowledge(db, member, identifier, reply, send):
    """Only an explicit response counts. Reading and refreshing never acknowledge work."""
    if not exists(db) or not reply.strip() or len(reply) > 2000:
        raise ValueError("expected a request and short reply")
    row = db.execute("SELECT * FROM panel_requests WHERE id=? AND recipient=?",
                     (identifier, member)).fetchone()
    if not row or row["status"] not in ("pending", "forwarded"):
        raise ValueError("no pending request for this member")
    db.execute("UPDATE panel_requests SET status='acknowledged',reply=? WHERE id=?", (reply, identifier))
    send(db, "ack", member, "@panel", f"#{identifier} · {reply}")
    return {"id": identifier, "status": "acknowledged"}


def guard(db, name, command):
    """Make a checkpoint compulsory even if a worker missed its last poll."""
    requests = history(db, name, current=True)
    if command == "close":
        for item in requests:
            if item["action"] == "stop" or item["status"] == "acknowledged":
                db.execute("UPDATE panel_requests SET status='closed' WHERE id=?", (item["id"],))
            else:
                # A real thread may have closed during a new request. Preserve the work for the lead.
                db.execute("UPDATE panel_requests SET recipient='lead',status='forwarded' WHERE id=?",
                           (item["id"],))
        return
    for item in requests:
        if item["action"] in ("stop", "pause") or command == "report":
            raise ValueError(f"panel request #{item['id']} · read {name} before {command}")
