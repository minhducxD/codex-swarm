"""Launch a temporary loopback panel with scoped requests for one local board."""

import argparse
from contextlib import closing
import hmac
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import re
import secrets
from socketserver import ThreadingTCPServer
import sqlite3
import subprocess
import sys
import threading
import time

import board
import controls


HOST = "127.0.0.1"
IDLE_SECONDS = 30 * 60
MAX_SECONDS = 8 * 60 * 60
ASSETS = Path(__file__).resolve().parents[1] / "panel"
TYPES = {
    "index.html": "text/html; charset=utf-8",
    "pixel.css": "text/css; charset=utf-8",
    "pixel.js": "text/javascript; charset=utf-8",
    "art.js": "text/javascript; charset=utf-8",
    "pixel.woff2": "font/woff2",
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "connect-src 'self'; img-src 'self'; font-src 'self'; base-uri 'none'; "
       "form-action 'none'; frame-ancestors 'none'")
TASK_FIELDS = ("name", "brief", "writes", "state", "reason", "requested_effort",
               "scope", "mode_at_reservation")


def proof(path, prefix, challenge):
    """Check the board and listener without disclosing a viewer URL to a recycled port."""
    message = ("swarm-panel-v1\0" + str(path) + "\0" + challenge).encode("utf-8")
    return hmac.digest(prefix.encode("ascii"), message, "sha256")


def recognized(path, record):
    pid, port, prefix = record
    if not (type(pid) is int and pid > 0 and type(port) is int and 0 < port <= 65535
            and isinstance(prefix, str) and re.fullmatch(r"/[a-zA-Z0-9_-]{43}/", prefix)):
        return False
    challenge = "/check/" + secrets.token_hex(16)
    try:
        with closing(HTTPConnection(HOST, port, timeout=1)) as conn:
            conn.request("GET", challenge)
            response = conn.getresponse()
            return response.status == 200 and hmac.compare_digest(
                response.read(33), proof(path, prefix, challenge))
    except (OSError, HTTPException):
        return False


def snapshot(path):
    """Recheck the path and origin for each poll, including after board replacement."""
    project = Path.cwd().resolve()
    # board_path(project, None) creates a board. This reader must never do so.
    board.require(path is not None and path.is_absolute(), "absolute --board required")
    path = board.board_path(project, path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        row = db.execute("SELECT * FROM board WHERE project=? AND path=?",
                         (str(project), str(path))).fetchone()
        board.require(row, "board origin mismatch")
        config = dict(row)
        settings = board.routing(config.get("mode", board.DEFAULT_MODE),
                                 config.get("lead", board.DEFAULT_LEAD),
                                 board.current_slots(config))
        tasks = []
        for row in db.execute("SELECT * FROM tasks ORDER BY rowid"):
            item = board.task(row)
            public = {key: item[key] for key in TASK_FIELDS}
            public["bound"] = item["thread"] is not None
            tasks.append(public)
        events = [dict(row) for row in db.execute(
            "SELECT id,kind,sender,recipient,text FROM events ORDER BY id")]
        sources = []
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sources'").fetchone():
            sources = [dict(row) for row in db.execute(
                "SELECT ref,owner,finding FROM sources ORDER BY rowid DESC")]
        metadata = board.profiles(db)
        requests = controls.history(db)
        return {"goal": config["goal"], "mode": settings["mode"], "lead": settings["lead"],
                **({"profiles": metadata} if metadata else {}),
                **({"controls": requests} if requests else {}),
                "slots": settings["slots"], "occupied": board.occupied_count(db),
                "tasks": tasks, "events": events, "sources": sources,
                "cursor": events[-1]["id"] if events else 0}


def record_request(path, payload):
    """No paths, native tool calls, commands or arbitrary SQL from the browser."""
    project = Path.cwd().resolve()
    path = board.board_path(project, path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=2)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN IMMEDIATE")
        board.require(db.execute("SELECT 1 FROM board WHERE project=? AND path=?",
                                 (str(project), str(path))).fetchone(), "board origin mismatch")
        return controls.submit(db, payload, board.send)


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass  # Request lines contain the secret.

    def reply(self, status, body=b"", content_type="text/plain; charset=utf-8"):
        self.send_response_only(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if status == 405:
            self.send_header("Allow", "GET")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        # Suppress the default HTML error pages, reflected input and server banner.
        self.reply(405 if code == 501 else code)

    def do_POST(self):
        self.close_connection = True
        server, headers = self.server, self.headers
        if self.requestline.split()[1] != server.prefix + "control":
            return self.reply(405)
        if (headers.get_all("Host") != [server.authority] or
                headers.get_all("Origin") != ["http://" + server.authority] or
                headers.get_all("X-Swarm") != ["panel"] or
                headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"):
            return self.reply(403)
        if headers.get_all("Content-Type") != ["application/json"]:
            return self.reply(415)
        lengths = headers.get_all("Content-Length") or []
        if len(lengths) != 1 or "Transfer-Encoding" in headers or not re.fullmatch("[0-9]{1,6}", lengths[0]):
            return self.reply(400)
        size = int(lengths[0])
        if size > 16384:
            return self.reply(413)
        try:
            body = self.rfile.read(size)
            if len(body) != size:
                return self.reply(400)
            payload = json.loads(body.decode("utf-8"))
            controls.validate(payload)
        except (ValueError, RecursionError, OSError):
            return self.reply(400)
        try:
            result = record_request(server.path, payload)
        except ValueError:
            return self.reply(409)
        except (sqlite3.Error, RuntimeError, OSError):
            return self.reply(503)
        server.last_valid = time.monotonic()
        self.reply(200, json.dumps(result).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        server = self.server
        if self.request_version == "HTTP/0.9" or self.headers.get_all("Host") != [server.authority]:
            return self.reply(403)
        # BaseHTTPRequestHandler collapses leading slashes in self.path.
        target = self.requestline.split()[1]
        if re.fullmatch(r"/check/[0-9a-f]{32}", target):
            server.last_valid = time.monotonic()
            return self.reply(200, proof(server.path, server.prefix, target),
                              "application/octet-stream")
        if not target.startswith(server.prefix):
            return self.reply(404)
        name = target[len(server.prefix):] or "index.html"
        if name == "state":
            try:
                body = json.dumps(snapshot(server.path)).encode("utf-8")
            except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, RuntimeError):
                return self.reply(503)
            content_type = "application/json; charset=utf-8"
        elif name in TYPES or name == "swarm.png":
            asset = (ASSETS.parent / "assets" if name == "swarm.png" else ASSETS) / name
            try:
                if asset.resolve(strict=True) != asset or not asset.is_file():
                    return self.reply(404)
                body = asset.read_bytes()
            except (OSError, RuntimeError):
                return self.reply(404)
            content_type = "image/png" if name == "swarm.png" else TYPES[name]
        else:
            return self.reply(404)
        server.last_valid = time.monotonic()
        self.reply(200, body, content_type)


class PanelServer(ThreadingTCPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass  # Never write request details or tracebacks to a log.

    def serve(self, path):
        self.path = path
        self.prefix = "/" + secrets.token_urlsafe(32) + "/"
        port = self.server_address[1]
        self.authority = f"{HOST}:{port}"
        self.last_valid = time.monotonic()
        end = self.last_valid + MAX_SECONDS
        # The launcher receives the capability privately, outside process arguments.
        print(json.dumps([os.getpid(), port, self.prefix]), flush=True)
        sys.stdout.close()
        while True:
            self.timeout = min(end, self.last_valid + IDLE_SECONDS) - time.monotonic()
            if self.timeout <= 0:
                return
            self.handle_request()


def launch(path):
    child = subprocess.Popen(
        [sys.executable, "-B", str(Path(__file__).resolve()), "--serve", "--board", str(path)],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        start_new_session=os.name != "nt", close_fds=True,
    )
    # Bound the pipe handshake even if the interpreter stalls before binding.
    timer = threading.Timer(5, child.kill)
    timer.start()
    try:
        with child.stdout:
            pid, port, prefix = json.loads(child.stdout.readline(256))
        timer.cancel()
        timer.join()
        # Probe the real route without proxies before advertising the viewer.
        with closing(HTTPConnection(HOST, port, timeout=2)) as connection:
            connection.request("GET", prefix + "state")
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError("board unavailable")
            response.read()
        return pid, port, prefix
    except BaseException:
        timer.cancel()
        child.kill()
        child.wait()
        raise


def ensure_panel(path):
    """Serialize launches per board using a private sidecar outside the installation."""
    snapshot(path)  # Confirm the caller's project and the recorded board origin.
    if any(not (ASSETS / name).is_file() for name in TYPES):
        raise FileNotFoundError("Incomplete swarm panel")
    registry = path.with_suffix(".viewer")
    if registry.is_symlink() or registry.resolve() != registry:
        raise ValueError("invalid viewer registry")
    if not registry.exists():
        try:
            registry.touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            pass  # A simultaneous request created it. SQLite serializes the rest.
    with closing(sqlite3.connect(registry.as_uri() + "?mode=rw", uri=True, timeout=8)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS viewer(pid INTEGER, port INTEGER, prefix TEXT)")
        record = db.execute("SELECT pid,port,prefix FROM viewer LIMIT 1").fetchone()
        reuse = bool(record and recognized(path, record))
        if not reuse:
            record = launch(path)
            db.execute("DELETE FROM viewer")
            db.execute("INSERT INTO viewer VALUES(?,?,?)", record)
        pid, port, prefix = record
        return {"url": f"http://{HOST}:{port}{prefix}", "pid": pid, "reused": reuse}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--board", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    board.require(args.board.is_absolute(), "absolute --board required")
    if args.serve:
        with PanelServer((HOST, 0), Handler) as server:
            server.serve(args.board)
    else:
        result = ensure_panel(args.board)
        url = result["url"] + ("#demo" if args.preview else "")
        print(json.dumps({"url": url, "pid": result["pid"]}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, HTTPException, sqlite3.Error):
        print(json.dumps({"error": "Could not start the panel for this project and board."}))
        raise SystemExit(1)
