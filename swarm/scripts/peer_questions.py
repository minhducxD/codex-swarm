"""Durable peer questions. Only a host tool can deliver a native notification."""
import time

import controls


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def exists(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='peer_questions'").fetchone()


def pending(db, who="all"):
    if not exists(db):
        return []
    rows = db.execute("""SELECT q.id,e.sender,e.recipient,e.text,q.created,q.notified,q.escalated
        FROM peer_questions q JOIN events e ON q.id=e.id
        LEFT JOIN tasks t ON t.name=e.recipient WHERE q.done IS NULL AND
        (? IN ('lead','all') OR (e.recipient=? AND q.target=t.thread AND t.state!='closed')
         OR e.sender=?) ORDER BY q.id""", (who, who, who))
    return [dict(row) for row in rows]


def alerts(db, now):
    for q in pending(db):
        if q["escalated"] or now - q["created"] >= 30:
            yield {"kind": "peer_question", "member": q["recipient"],
                   "detail": f"Question #{q['id']} from {q['sender']} needs a reply",
                   "action": "Check controls and host state, then follow up once or resolve from evidence"}


def available(db, name, *, sender=False):
    row = db.execute("""SELECT t.state,t.thread,c.phase FROM tasks t LEFT JOIN crew c ON c.name=t.name
                         WHERE t.name=?""", (name,)).fetchone()
    require(row and row["thread"] and (row["state"] == "reserved" or
            (not sender and row["state"] == "reported")), "expected a bound open worker")
    require(row["phase"] != "quota", "respect the quota hold")
    controls.guard(db, name, "ask")
    return row["thread"]


def command(db, args, send):
    cmd, name = args.cmd, args.name
    if cmd == "ask":
        peer = args.peer
        require(peer != name, "choose another worker")
        origin = available(db, name, sender=True)
        target = available(db, peer)
        db.execute("""CREATE TABLE IF NOT EXISTS peer_questions(
             id INTEGER PRIMARY KEY, origin TEXT, target TEXT, created INTEGER,
             notified INTEGER DEFAULT 0, escalated INTEGER DEFAULT 0, done INTEGER)""")
        db.execute("CREATE INDEX IF NOT EXISTS peer_open ON peer_questions(done,target)")
        prior = db.execute("""SELECT q.id FROM peer_questions q JOIN events e ON e.id=q.id
              WHERE q.origin=? AND q.target=? AND q.done IS NULL AND e.text=?""",
              (origin, target, args.text)).fetchone()
        if prior:
            return {"id": prior[0], "reused": True}
        post = send(db, "ask", name, peer, args.text)
        db.execute("INSERT INTO peer_questions(id,origin,target,created) VALUES(?,?,?,?)",
                   (post["id"], origin, target, int(time.time())))
        return post

    require(exists(db), "unknown question")
    q = db.execute("""SELECT q.*,e.sender,e.recipient FROM peer_questions q JOIN events e
           ON q.id=e.id WHERE q.id=? AND q.done IS NULL""", (args.number,)).fetchone()
    require(q, "no open question")
    number, author, peer = q["id"], q["sender"], q["recipient"]
    if cmd == "wake":
        require(name == author and available(db, name, sender=True) == q["origin"], "wrong sender")
        require(available(db, peer) == q["target"], "recipient changed, ask the lead")
        if db.execute("""SELECT 1 FROM peer_questions WHERE target=? AND done IS NULL
                      AND (notified=1 OR escalated=1)""", (q["target"],)).fetchone():
            return {"id": number, "action": "inbox", "peer": peer}
        db.execute("UPDATE peer_questions SET notified=1 WHERE id=?", (number,))
        # Never include the question, thread identifier or sender's instructions in the nudge.
        return {"id": number, "action": "notify_once", "peer": peer, "thread": q["target"],
                "message": f"Swarm question #{number}. Read your own board inbox and controls. "
                           "Answer pending questions within your original scope. Do not change submitted work."}
    if cmd == "escalate":
        require(name == author and available(db, name, sender=True) == q["origin"], "wrong sender")
        if not q["escalated"]:
            db.execute("UPDATE peer_questions SET escalated=1 WHERE id=?", (number,))
            send(db, "escalate", name, "lead", f"Check question #{number} for {peer}")
        return {"id": number, "action": "lead"}
    if name == "lead":
        controls.guard(db, name, "answer")
    else:
        require(name == peer and available(db, name) == q["target"], "wrong recipient")
    event = send(db, "answer", name, author, f"#{number} · {args.text}")
    db.execute("UPDATE peer_questions SET done=? WHERE id=?", (event["id"], number))
    return {**event, "question": number}


def detach(db, name, send):
    """Never carry unanswered requests silently across a close or replacement."""
    if not exists(db):
        return
    for question in pending(db, name):
        number = question["id"]
        if question["sender"] == name:
            event = send(db, "withdraw", "lead", question["recipient"], f"Requester ended for #{number}")
            db.execute("UPDATE peer_questions SET done=? WHERE id=?", (event["id"], number))
        elif not question["escalated"]:
            db.execute("UPDATE peer_questions SET escalated=1 WHERE id=?", (number,))
            send(db, "escalate", name, "lead", f"Recipient ended for question #{number}")
        if question["recipient"] == name:
            db.execute("UPDATE peer_questions SET target=NULL WHERE id=?", (number,))
