"""The local page and the background service.

The page is served on 127.0.0.1 only, so no other device can open it. Requests must also name
this machine as the host and, to change anything, carry a token that only the page has; that
keeps other websites open in the same browser out."""
from __future__ import annotations

import json
import re
import secrets
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources

from . import COMMAND, VERSION, config, engine, packet, readable, sources, store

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
# A reading page shows a stranger's words: no scripts at all, nothing fetched, never in a frame.
READ_CSP = ("default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; font-src data:; base-uri 'none'; "
            "form-action 'none'; frame-ancestors 'none'")
STILL_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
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
    from . import connectors, manage
    app = connectors.get(cfg["phone_app"])
    d = store.read()
    for j in d["jobs"]:
        j["title"] = packet.shown(j.get("title", ""))
    jobs = [{k: j.get(k, "") for k in PUBLIC} for j in d["jobs"]]
    newest = sorted(jobs, key=lambda j: max(j["times"].values(), default=""), reverse=True)
    queue = [{k: j.get(k, "") for k in PUBLIC} for j in engine.waiting(d)]
    waiting_keys = {j["key"] for j in queue}
    return {"version": VERSION, "folder": str(cfg.captures_root), "use": cfg.use,
            "phone": bool(app), "list": app.list_name() if app else "", "lines": manage.use_lines(cfg),
            "counts": engine.tally(d),
            "queue": queue,
            "decided": [j for j in newest if j["state"] in ("captured", "delivered") and j["key"] not in waiting_keys][:30],
            "active": [j for j in jobs if j["state"] in ("ready", "capturing")],
            "failed": [j for j in newest if j["state"] == "failed"][:20]}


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
        self._send(403, {"error": "This page only opens on this computer."})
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
        m = re.fullmatch(r"/read/([0-9a-f]{10})(?:/(\d{1,3}))?", path)
        if m:
            return self._read_page(m.group(1), m.group(2))
        self._send(404, {"error": "not found"})

    def _read_page(self, key: str, still: str | None):
        """The reading page of one known capture, or one of its stills by number. The page is built
        afresh from the capture, escaped, so no HTML file in the captures folder is ever served:
        anything a session wrote or changed there stays off this address."""
        cfg = config.load()
        j = next((x for x in store.read()["jobs"] if x["key"] == key and x["packet"]), None)
        try:
            text = (cfg.packets / j["packet"]).read_text(encoding="utf-8-sig") if j else ""
        except OSError:
            text = ""
        if not packet.fields(text):
            return self._send(404, {"error": "That capture is not in the captures folder."})
        if still is None:
            return self._send(200, readable.render(text, f"/read/{key}").encode(), "text/html; charset=utf-8",
                              {"Content-Security-Policy": READ_CSP})
        try:
            f = (cfg.packets / readable.stills(text)[int(still)]).resolve()
            if not f.is_relative_to(cfg.media.resolve()):
                raise OSError
            body = f.read_bytes()
        except (IndexError, OSError):
            return self._send(404, {"error": "not found"})
        self._send(200, body, STILL_TYPES.get(f.suffix.lower(), "application/octet-stream"),
                   {"Content-Security-Policy": READ_CSP})

    def do_POST(self):
        if not self._local():
            return
        if not secrets.compare_digest(self.headers.get("X-SMS-Token", ""), self.server.token):
            return self._send(403, {"error": "Reload the page and try again."})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 <= n <= 1_000_000:
                return self._send(413, {"error": "That is too much text at once."})
            b = json.loads(self.rfile.read(n) or b"{}")
            cfg = config.load()
            if self.path == "/api/add":
                url = sources.first_url(str(b.get("link", "")))
                if not url:
                    return self._send(400, {"error": "That does not look like a link."})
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
            if self.path == "/api/use":
                use = str(b.get("use", ""))
                if use not in config.USES:
                    return self._send(400, {"error": "Choose read, ai or agent."})
                cfg.data["use"] = use
                config.save(cfg)
                return self._send(200, {"ok": True})
            if self.path in ("/api/review", "/api/folder"):     # neither takes anything from the browser
                from . import manage
                if self.path == "/api/folder":
                    manage.open_folder(cfg)
                    return self._send(200, {"ok": True})
                engine.read_verdicts(cfg)
                out, n, left = manage.review_file(cfg)
                return self._send(200, {"file": out.name, "count": n, "left": left})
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
            self._send(500, {"error": f"That did not work. Run: {COMMAND} --diagnose"})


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
