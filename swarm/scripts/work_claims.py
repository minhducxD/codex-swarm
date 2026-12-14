"""Board-local duplicate checks. All mutations use the caller's immediate transaction."""

import json
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def brief_key(brief, writes):
    text = normalize(brief).rstrip(" .?!")
    paths = sorted(set(str(path).replace("\\", "/").casefold() for path in writes))
    return json.dumps([text, paths], ensure_ascii=False)


def ensure_schema(db):
    if any(col["name"] == "brief_key" for col in db.execute("PRAGMA table_info(tasks)")):
        return
    db.execute("ALTER TABLE tasks ADD COLUMN scope TEXT")
    db.execute("ALTER TABLE tasks ADD COLUMN brief_key TEXT")
    db.execute("CREATE INDEX tasks_by_scope ON tasks(scope)")
    db.execute("CREATE INDEX tasks_by_brief ON tasks(brief_key)")
    db.execute("CREATE TABLE sources(ref TEXT PRIMARY KEY, owner TEXT NOT NULL, finding TEXT)")
    db.execute("CREATE INDEX pending_sources ON sources(owner) WHERE finding IS NULL")
    # Keep all prior assignments, even if historical briefs were identical.
    for row in db.execute("SELECT name,brief,writes FROM tasks").fetchall():
        key = brief_key(row["brief"], json.loads(row["writes"]))
        db.execute("UPDATE tasks SET brief_key=? WHERE name=?", (key, row["name"]))


def matching_job(db, mode, scope, key, current=None):
    if mode != "ultra" and scope is None:
        return None
    # When switching modes, prefer existing results, then active owners, then the
    # earliest queued task. Two old queued copies must not block each other.
    row = db.execute("""
        SELECT name,state,scope FROM tasks WHERE scope=? OR brief_key=?
        ORDER BY CASE state WHEN 'queued' THEN 1 ELSE 0 END, rowid LIMIT 1
    """, (scope, key)).fetchone()
    if not row or row["name"] == current:
        return None
    return {"owner": row["name"], "state": row["state"],
            "match": "scope" if scope and row["scope"] == scope else "brief"}


def canonical_ref(ref):
    """Strip common tracking noise. Keep path case and content-bearing query parameters."""
    ref = ref.strip()
    url = urlsplit(ref)
    if url.scheme.lower() not in ("http", "https"):
        return ref
    if not url.hostname or url.username is not None or url.password is not None:
        raise ValueError("provide a public URL or a stable source ID without credentials")
    query = [(k, v) for k, v in parse_qsl(url.query, keep_blank_values=True)
             if not k.casefold().startswith("utm_") and k.casefold() not in ("fbclid", "gclid")]
    return urlunsplit((url.scheme.lower(), url.netloc.lower(), url.path or "/", urlencode(query), ""))


def source(db, name, ref, finding):
    if name != "lead" and not db.execute(
        "SELECT 1 FROM tasks WHERE name=? AND state='reserved'", (name,)
    ).fetchone():
        raise ValueError("only an active worker or lead can claim a source")
    ref = canonical_ref(ref)
    row = db.execute("SELECT owner,finding FROM sources WHERE ref=?", (ref,)).fetchone()
    if finding is not None:
        if not row or row["owner"] != name:
            raise ValueError("claim the source first, or ask its owner for the finding")
        db.execute("UPDATE sources SET finding=? WHERE ref=?", (finding, ref))
        return {"action": "recorded", "ref": ref, "owner": name}
    if not row:
        db.execute("INSERT INTO sources(ref,owner) VALUES(?,?)", (ref, name))
        return {"action": "inspect", "ref": ref, "owner": name}
    action = "reuse" if row["finding"] else ("inspect" if row["owner"] == name else "ask")
    return {"action": action, "ref": ref, **dict(row)}
