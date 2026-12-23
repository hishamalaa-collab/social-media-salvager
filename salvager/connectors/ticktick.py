"""TickTick, the worked example of a connector.

Each person registers their own TickTick developer app (free, about 10 to 15 minutes) and signs
in with their own account. SMS ships with no client ID or secret. The sign-in is kept in
ticktick.json in the app folder, readable only by this user, never in the captures folder.

API: https://developer.ticktick.com/docs#/openapi
"""
from __future__ import annotations

import base64
import contextlib
import http.server
import json
import os
import secrets
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from .. import COMMAND
from ..config import WINDOWS, app_dir, copy_text
from . import Connector, SignInNeeded, Task

API = "https://api.ticktick.com/open/v1"
AUTHORIZE = "https://ticktick.com/oauth/authorize"
TOKEN = "https://ticktick.com/oauth/token"
SCOPE = "tasks:read tasks:write"
PORT = 8379
REDIRECT = f"http://localhost:{PORT}/ticktick"
NEW_LIST = "SMS saves"
APPS_PAGE = "https://developer.ticktick.com/manage"

INTRO = """
Connect TickTick: about 10 to 15 minutes, once.
You make a small "app" of your own at TickTick, so SMS can read one list and tick what it captured.

Use the same TickTick account as on your phone. Signed in to another one? Sign out first."""


def _step(n: int, text: str):
    print(f"\nStep {n} of 6. {text}")


def answer_page(ok: bool) -> bytes:
    """What the browser shows after Allow: a small page in the look of SMS."""
    from .. import look
    words = "TickTick is connected. You can close this tab." if ok else "TickTick did not connect. Go back to the setup window."
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Social Media Salvager</title>{look.icon()}<style>{look.fonts()}
*{{box-sizing:border-box}}body{{margin:0;background:#F4F3F0;color:#2A2324;font:400 18px/1.5 "IBM Plex Sans",Arial,sans-serif}}
header{{display:flex;gap:12px;align-items:center;background:#661A22;color:#F1ECE4;padding:20px 24px;font:700 22px/1.15 Kufam,Arial,sans-serif}}
p{{margin:0;padding:40px 24px;font-weight:600}}</style></head>
<body><header>{look.mark()}Social Media Salvager</header><p>{words}</p></body></html>""".encode()


class TickTick(Connector):
    name, key = "TickTick", "ticktick"

    def __init__(self):
        self.path = app_dir() / "ticktick.json"

    # ---------------------------------------------------------- the saved sign-in

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, d: dict):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
        if not WINDOWS:
            os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    def is_set_up(self) -> bool:
        d = self._load()
        return bool(d.get("access_token") and d.get("list_id"))

    def list_name(self) -> str:
        return self._load().get("list_name", "")

    def describe(self) -> str:
        d = self._load()
        if not d:
            return "TickTick: not set up"
        left = ""
        if d.get("obtained") and d.get("expires_in"):
            days = int((d["obtained"] + d["expires_in"] - time.time()) // 86400)
            left = f", sign-in good for about {days} more days" if days > 0 else ", sign-in has run out"
        return f"TickTick: {'signed in' if d.get('access_token') else 'not signed in'}, " \
               f"{'a list is chosen' if d.get('list_id') else 'no list chosen'}{left}"

    # ---------------------------------------------------------- talking to TickTick

    def _req(self, method: str, path: str, body: dict | None = None):
        d = self._load()
        if not d.get("access_token"):
            raise SignInNeeded(f"TickTick is not signed in. Run: {COMMAND} --ticktick")
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(API + path, data=data, method=method, headers={
            "Authorization": f"Bearer {d['access_token']}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SignInNeeded(f"TickTick no longer accepts the sign-in. Run: {COMMAND} --ticktick") from None
            if e.code == 404 and path.startswith("/project/"):
                raise SignInNeeded(f"The TickTick list SMS reads is gone. Pick another: {COMMAND} --ticktick") from None
            raise
        return json.loads(raw) if raw.strip() else None

    def open_tasks(self) -> list[Task]:
        lid = self._load().get("list_id", "")
        if not lid:
            raise SignInNeeded(f"No TickTick list is chosen. Run: {COMMAND} --ticktick")
        data = self._req("GET", f"/project/{urllib.parse.quote(lid, safe='')}/data") or {}
        return [Task(ref=str(t["id"]), title=t.get("title") or "", note=(t.get("content") or t.get("desc") or "").strip(),
                     tags=list(t.get("tags") or []))
                for t in data.get("tasks", []) if t.get("status", 0) == 0 and t.get("id")]

    def mark_done(self, ref: str) -> None:
        lid = self._load().get("list_id", "")
        self._req("POST", f"/project/{urllib.parse.quote(lid, safe='')}/task/{urllib.parse.quote(ref, safe='')}/complete")

    # ---------------------------------------------------------- the guided setup

    def setup(self) -> None:
        d = self._load()
        print(INTRO)
        _step(1, "Open TickTick's developer page and sign in.")
        input("  Press Enter to open it: ")
        with contextlib.suppress(Exception):
            webbrowser.open(APPS_PAGE)
        print(f"  If it did not open: {APPS_PAGE}")
        input("  Signed in? Press Enter: ")
        _step(2, 'Click "+ App Name", type SMS, and save.')
        input("  Done? Press Enter: ")
        _step(3, 'Open the new SMS app and click Edit. Paste this address in "OAuth redirect URL", and save.')
        print(f"      {REDIRECT}")
        if copy_text(REDIRECT):
            print("  It is already copied: click in the box and press Ctrl+V." if WINDOWS
                  else "  It is already copied: click in the box and press Cmd+V.")
        input("  Saved? Press Enter: ")
        _step(4, "Copy the Client ID, then the Client Secret, from that page. Paste each one here.")
        old_id = d.get("client_id", "")
        cid = input(f"  Client ID{' [keep the one saved]' if old_id else ''}: ").strip() or old_id
        old_secret = d.get("client_secret", "")
        secret = input(f"  Client Secret{' [keep the one saved]' if old_secret else ''}: ").strip() or old_secret
        if not cid or not secret:
            raise SystemExit("Both the Client ID and the Client Secret are needed. Nothing was changed.")
        token = self._sign_in(cid, secret)
        d.update(client_id=cid, client_secret=secret, access_token=token["access_token"],
                 expires_in=int(token.get("expires_in") or 0), obtained=int(time.time()))
        self._save(d)
        d["list_id"], d["list_name"] = self._pick_list(d.get("list_id", ""))
        self._save(d)
        print(f"\nConnected. Share a post to {d['list_name']} and it appears on your page.")

    def _sign_in(self, cid: str, secret: str) -> dict:
        state = secrets.token_urlsafe(16)
        got: dict = {}

        class Answer(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                if q.get("state", [""])[0] == state:
                    got.update({k: v[0] for k, v in q.items()})
                ok = "code" in got
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
                                                            "font-src data:; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(answer_page(ok))

            def log_message(self, *a):
                pass

        try:
            srv = http.server.HTTPServer(("localhost", PORT), Answer)
        except OSError:
            raise SystemExit(f"Port {PORT} is in use, so the TickTick sign-in cannot finish. Close the other "
                             "program that uses it, or the other SMS setup window, and try again.") from None
        srv.timeout = 5
        url = AUTHORIZE + "?" + urllib.parse.urlencode({"scope": SCOPE, "client_id": cid, "state": state,
                                                        "redirect_uri": REDIRECT, "response_type": "code"})
        _step(5, "Your browser opens TickTick again. Click Allow.")
        input("  Press Enter to open it: ")
        print(f"  If it did not open, copy this address into your browser:\n{url}")
        webbrowser.open(url)
        end = time.monotonic() + 300
        try:
            while "code" not in got and "error" not in got and time.monotonic() < end:
                srv.handle_request()
        finally:
            srv.server_close()
        if "code" not in got:
            raise SystemExit("TickTick did not send a sign-in within five minutes, or it was refused. "
                             f"Check the redirect URL is exactly {REDIRECT} and run {COMMAND} --ticktick again.")
        basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        body = urllib.parse.urlencode({"code": got["code"], "grant_type": "authorization_code",
                                       "scope": SCOPE, "redirect_uri": REDIRECT}).encode()
        req = urllib.request.Request(TOKEN, data=body, method="POST", headers={
            "Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                token = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise SystemExit(f"TickTick refused the sign-in ({e.code}). Check the Client ID and Client Secret, "
                             f"then run {COMMAND} --ticktick again.") from None
        except (urllib.error.URLError, socket.timeout):
            raise SystemExit("TickTick could not be reached. Check the connection and try again.") from None
        if not token.get("access_token"):
            raise SystemExit("TickTick answered without a sign-in. Run the setup again.")
        return token

    def _pick_list(self, current: str) -> tuple[str, str]:
        lists = [p for p in (self._req("GET", "/project") or []) if not p.get("closed")]
        _step(6, "Which list should SMS read? Use it only for posts you save.")
        print(f'  1. Make a new list called "{NEW_LIST}" (suggested)')
        for i, p in enumerate(lists, 2):
            print(f"  {i}. {p.get('name', '')}{'   (the one chosen now)' if p['id'] == current else ''}")
        while True:
            a = input("Number [1]: ").strip() or "1"
            if a.isdigit() and 1 <= int(a) <= len(lists) + 1:
                break
            print("  Please type one of the numbers.")
        if a == "1":
            same = next((p for p in lists if p.get("name", "").strip().lower() == NEW_LIST.lower()), None)
            if same:
                return same["id"], same["name"]
            made = self._req("POST", "/project", {"name": NEW_LIST, "kind": "TASK"})
            return made["id"], made.get("name") or NEW_LIST
        p = lists[int(a) - 2]
        return p["id"], p.get("name", "")
