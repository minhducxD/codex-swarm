"""Board-local duplicate checks. All mutations use the caller's immediate transaction."""

import json
import posixpath
import re
import unicodedata
from collections import Counter
from pathlib import PurePosixPath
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


# Advisory only. Keep unknown words, identifiers and qualifiers as required
# terms, even in long templates where a single changed word matters.
_ALIASES = {
    alias: concept
    for concept, aliases in {
        "question": "questions ask asks asked asking hỏi",
        "viewer": "viewers audience audiences people",
        "comment": "comments",
        "video": "videos clip clips",
        "creator": "creators",
        "similar": "comparable",
        "trend": "trends",
        "collect": "list gather extract identify find enumerate compile",
        "review": "audit inspect check examine",
        "summarize": "summarise summary",
        "youtube": "yt",
    }.items()
    for alias in aliases.split()
}
_PHRASES = {
    "want to know": "question", "comment section": "comment",
    "câu hỏi": "question", "khán giả": "viewer", "người xem": "viewer",
    "mọi người": "viewer", "bình luận": "comment", "liệt kê": "collect",
    "thu thập": "collect", "tổng hợp": "collect", "phần bình luận": "comment",
    "tìm": "collect", "xu hướng": "trend", "tóm tắt": "summarize",
}
_PHRASE = re.compile(r"\b(?:" + "|".join(_PHRASES) + r")\b")
_URL = re.compile(r"https?://\S+", re.I)
_WORD = re.compile(r"\w+(?:[./:-]\w+)*(?:\+\+|#)?")
_FILLER = frozenset("""
    a an the of in on from for under about by at to and are is do did does
    which what how please
    các những của trong dưới từ trên về đã đang gì nào hãy được
""".split())
_ACTIONS = {"collect", "review"}
_CONTEXT = _ACTIONS | {"viewer", "comment"}


def _terms(brief):
    # A URL can contain a case-sensitive video ID or source path.
    words = set(_URL.findall(brief))
    text = normalize(_URL.sub(" ", brief))
    text = _PHRASE.sub(lambda m: _PHRASES[m[0]], text)
    words.update(_ALIASES.get(w, w) for w in _WORD.findall(text) if w not in _FILLER)
    return frozenset(words)


def _paths(writes):
    return {PurePosixPath(posixpath.normpath(str(path).replace("\\", "/").casefold()))
            for path in writes}


def _rank(candidates, terms, paths, limit):
    matches = []
    for owner, brief, state, scope, other, targets in candidates:
        shared = terms & other
        # A question can imply collection without naming an action.
        # Conflicting explicit actions should stay separate.
        if len(shared) < 2 or ((terms - other) & _ACTIONS and (other - terms) & _ACTIONS):
            continue
        score = len(shared) / len(terms | other)
        if score < 0.6:
            continue
        if paths and targets and not any(
            p.is_relative_to(q) or q.is_relative_to(p) for p in paths for q in targets
        ):
            continue
        matches.append({
            "owner": owner, "brief": brief, "state": state, "scope": scope,
            "score": round(score, 3),
            "evidence": {"shared_terms": sorted(shared),
                         "differing_terms": sorted(terms ^ other),
                         "overlapping_writes": bool(paths and targets)},
        })
    # Stable sorting breaks ties in board insertion order.
    return sorted(matches, key=lambda match: -match["score"])[:limit]


def similar_jobs_batch(db, jobs, limit=3):
    """Look up (name, brief, writes) triples after insertion, in wave order.

    Each member sees prior work and earlier members only. Index once per
    transaction, never cache across boards or rollbacks.
    """
    queries = {name: (_terms(brief), _paths(writes)) for name, brief, writes in jobs}
    if not queries or limit <= 0:
        return {name: [] for name in queries}
    buckets = {terms - _CONTEXT: [] for terms, _ in queries.values()}
    # A read-only wave needs only the first limit owners per distinct term
    # set. At most 2**len(_CONTEXT) such sets share a bucket. A writer may
    # need to skip disjoint paths, so search all rows for a single lookup.
    cap = limit
    if any(paths for _, paths in queries.values()):
        cap = None if len(queries) == 1 else max(64, 4 * limit)
    counts = Counter()
    pending = {}
    # Read-only queries also work on boards predating scope and brief_key.
    columns = {row[1] for row in db.execute("PRAGMA table_info(tasks)")}
    extra = "scope, brief_key" if "brief_key" in columns else "NULL, NULL"
    rows = db.execute(f"SELECT name, brief, state, writes, {extra} FROM tasks ORDER BY rowid")
    for name, brief, state, writes, scope, key in rows:
        if name in queries:
            pending[name] = (brief, state, scope)
            continue
        terms = _terms(brief)
        bucket = buckets.get(terms - _CONTEXT)
        if bucket is not None and (cap is None or counts[terms] < cap):
            targets = json.loads(key)[1] if key else json.loads(writes)
            bucket.append((name, brief, state, scope, terms, _paths(targets)))
            counts[terms] += 1

    results = {}
    for name, (terms, paths) in queries.items():
        bucket = buckets[terms - _CONTEXT]
        results[name] = _rank(bucket, terms, paths, limit)
        if name in pending and (cap is None or counts[terms] < cap):
            brief, state, scope = pending[name]
            bucket.append((name, brief, state, scope, terms, paths))
            counts[terms] += 1
    return results


def similar_jobs(db, brief, writes, current=None, limit=3):
    """Return overlap evidence for coordinator review. Never claim or merge."""
    return similar_jobs_batch(db, [(current, brief, writes)], limit)[current]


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
