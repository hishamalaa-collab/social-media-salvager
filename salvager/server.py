"""The local page and the background service.

The page is served on 127.0.0.1 only, so no other device can open it. Requests must also name
this machine as the host and, to change anything, carry a token that only the page has; that
keeps other websites open in the same browser out."""
from __future__ import annotations

import json
import secrets
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources

from . import VERSION, config, engine, packet, sources, store

HOST = "127.0.0.1"
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/ha-mark.svg": ("ha-mark.svg", "image/svg+xml"),
          "/fonts/kufam-700.ttf": ("fonts/kufam-700.ttf", "font/ttf"),
          "/fonts/plex-400.ttf": ("fonts/plex-400.ttf", "font/ttf"),
          "/fonts/plex-600.ttf": ("fonts/plex-600.ttf", "font/ttf"),
          "/fonts/plex-arabic-400.ttf": ("fonts/plex-arabic-400.ttf", "font/ttf"),
          "/fonts/plex-arabic-600.ttf": ("fonts/plex-arabic-600.ttf", "font/ttf")}
CSP = ("default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'nonce-{n}'; font-src 'self'; img-src 'self'; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
PUBLIC = ("key", "id", "url", "source", "kind", "title", "author", "note", "state", "incomplete", "missing",
          "reason", "ack", "problem", "verdict", "adopt_as", "verdict_reason", "adopted_to", "park_until",
          "verdict_date", "due", "packet", "next_try", "times")


def token_path():
    return store.state_dir() / "page-token"


def token() -> str:
    p = token_path()
    if not p.exists():
        store.write_text(p, secrets.token_urlsafe(24))
    return p.read_text(encoding="utf-8").strip()


def snapshot(cfg) -> dict:
    d = store.read()
    jobs = [{k: j.get(k, "") for k in PUBLIC} for j in d["jobs"]]
    newest = sorted(jobs, key=lambda j: max(j["times"].values(), default=""), reverse=True)
    queue = [{k: j.get(k, "") for k in PUBLIC} for j in engine.waiting(d)]
    waiting_keys = {j["key"] for j in queue}
    return {"version": VERSION, "ending": cfg["ending"], "folder": str(cfg.captures_root),
            "counts": {s: sum(j["state"] == s for j in jobs) for s in store.STATES},
            "waiting": len(queue),
            "queue": queue,
            "decided": [j for j in newest if j["state"] in ("captured", "delivered") and j["key"] not in waiting_keys][:30],
            "active": [j for j in jobs if j["state"] in ("ready", "capturing")],
            "failed": [j for j in newest if j["state"] == "failed"][:20],
            "recent": [j for j in newest if j["state"] in ("captured", "delivered")][:30]}


class Service(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"     # on Windows this would let two copies share the port

    def __init__(self, port: int):
        super().__init__((HOST, port), Handler)
        self.token = token()
        self.wake = threading.Event()
        self.stopping = threading.Event()


class Handler(BaseHTTPRequestHandler):
    server: Service
    server_version = "SMS"
    sys_version = ""
    timeout = 30

    def log_message(self, *a):
        pass

    def _send(self, code: int, body, kind="application/json; charset=utf-8", extra: dict | None = None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                     "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                     "Cross-Origin-Resource-Policy": "same-origin", **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _local(self) -> bool:
        port = self.server.server_address[1]
        if self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self._send(403, {"error": "this page only answers on this computer"})
        return False

    def do_GET(self):
        if not self._local():
            return
        path, _, query = self.path.partition("?")
        if path in ASSETS:
            name, kind = ASSETS[path]
            try:
                body = resources.files("salvager").joinpath("page", *name.split("/")).read_bytes()
            except OSError:
                return self._send(404, {"error": "not found"})
            if path != "/":
                return self._send(200, body, kind, {"Cache-Control": "max-age=86400"})
            nonce = secrets.token_urlsafe(16)
            body = body.replace(b"{{nonce}}", nonce.encode()).replace(b"{{token}}", self.server.token.encode())
            return self._send(200, body, kind, {"Content-Security-Policy": CSP.format(n=nonce)})
        if path == "/api/ping":
            return self._send(200, {"app": "social-media-salvager", "version": VERSION})
        if path == "/api/status":
            return self._send(200, snapshot(config.load()))
        if path.startswith("/api/packet/"):
            cfg = config.load()
            j = store.find(store.read(), path.rsplit("/", 1)[-1])
            p = cfg.packets / j["packet"] if j and j["packet"] else None
            if not p or not p.is_file():
                return self._send(404, {"error": "that packet is not in the captures folder"})
            parts = packet.split(p.read_text(encoding="utf-8-sig"))
            return self._send(200, {"text": parts[1].strip() if parts else ""})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._local():
            return
        if not secrets.compare_digest(self.headers.get("X-SMS-Token", ""), self.server.token):
            return self._send(403, {"error": "reload the page and try again"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 <= n <= 1_000_000:
                return self._send(413, {"error": "too much text at once"})
            b = json.loads(self.rfile.read(n) or b"{}")
            cfg = config.load()
            if self.path == "/api/add":
                url = sources.first_url(str(b.get("link", "")))
                if not url:
                    return self._send(400, {"error": "that does not look like a link"})
                job, new = engine.add(url, str(b.get("note", "")), "the page")
                self.server.wake.set()
                return self._send(200, {"new": new, "state": job["state"]})
            if self.path == "/api/decide":
                v = engine.decide(cfg, str(b.get("key", "")), str(b.get("box", "")), str(b.get("line", "")))
                return self._send(200, {"ok": True, "decision": packet.decision_word(v)})
            if self.path == "/api/verdict":
                engine.give_verdict(cfg, str(b.get("key", "")), str(b.get("verdict", "")), str(b.get("reason", "")),
                                    str(b.get("to", "")), str(b.get("until", "")))
                return self._send(200, {"ok": True})
            if self.path == "/api/paste":
                return self._send(200, {"lines": engine.paste_verdicts(cfg, str(b.get("text", "")))})
            if self.path == "/api/retry":
                with store.change() as d:
                    j = store.find(d, str(b.get("key", "")))
                    if j and j["state"] == "failed":
                        j.update(state="ready", attempts=0, next_try="", reason="", detail="")
                self.server.wake.set()
                return self._send(200, {"ok": True})
            if self.path == "/api/dismiss":
                with store.change() as d:
                    j = store.find(d, str(b.get("key", "")))
                    if j and j["state"] == "failed":
                        d["jobs"].remove(j)
                return self._send(200, {"ok": True})
            if self.path == "/api/stop":
                self._send(200, {"ok": True})
                self.server.stopping.set()
                self.server.wake.set()
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            self._send(404, {"error": "not found"})
        except ValueError as e:
            self._send(400, {"error": str(e)})
        except Exception as e:
            engine.log(f"page error: {type(e).__name__}: {e}")
            self._send(500, {"error": "that did not work; see --diagnose"})


def _watch(srv: Service):
    """Every two minutes (or at once, when the page adds something) do one pass."""
    while not srv.stopping.is_set():
        wait = 120
        try:
            cfg = config.load()
            wait = max(15, int(cfg["check_every_seconds"]))
            engine.run_once(cfg, settle=10)
        except Exception as e:
            engine.log(f"watcher: {type(e).__name__}: {e}")
        srv.wake.wait(wait)
        srv.wake.clear()


def _be_gentle():
    """Let the person's own programs go first while a video is being transcribed."""
    try:
        if sys.platform == "win32":
            import ctypes
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)   # below normal
        else:
            import os
            os.nice(10)
    except Exception:
        pass


def serve():
    """The background service: the page and the watcher in one process."""
    srv = Service(int(config.load()["port"]))         # a second copy stops here: the port is taken
    _be_gentle()
    threading.Thread(target=_watch, args=(srv,), daemon=True).start()
    engine.log("service started")
    srv.serve_forever()
    engine.log("service stopped")


_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # never through a proxy


def running() -> bool:
    try:
        with _direct.open(f"http://{HOST}:{config.load()['port']}/api/ping", timeout=2) as r:
            return json.loads(r.read()).get("app") == "social-media-salvager"
    except Exception:
        return False


def tell(path: str, body: dict | None = None) -> dict:
    """Talk to the running service from the command line."""
    req = urllib.request.Request(f"http://{HOST}:{config.load()['port']}{path}", method="POST",
                                 data=json.dumps(body or {}).encode(),
                                 headers={"X-SMS-Token": token(), "Content-Type": "application/json"})
    with _direct.open(req, timeout=10) as r:
        return json.loads(r.read())
