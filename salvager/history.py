"""history.html: one self-contained page in the captures folder, the full record of every capture,
newest first: what it is, why it was shared, where it stands, the decision and what was made.
Plain HTML that reads with scripts off (a phone's file preview); a small script adds the search
box where scripts run. No server, no outside requests. Everything that came from the internet,
and everything a session wrote, is escaped."""
from __future__ import annotations

import html
import re
import urllib.parse
from pathlib import Path

from . import VERSION, look, packet, store
from .config import Config
from .packet import one_line, uk_date

STYLE = """
:root{--ox:#661A22;--deep:#421116;--bone:#F1ECE4;--porc:#F4F3F0;--ink:#2A2324;--muted:#6C6260;
--hair:#B9AEAA;--rule:#857672;--gold:#D9A842;--golddk:#8E6A22;--garnet:#9B2C33;--stone:#E6DED6}
*{box-sizing:border-box}
body{margin:0;background:var(--porc);color:var(--ink);
font:16px/1.55 "IBM Plex Sans","IBM Plex Sans Arabic","Segoe UI",Roboto,Arial,sans-serif}
header{background:var(--ox);color:var(--bone);padding:20px 20px 18px}
header h1{margin:0;font:700 26px/1.1 Kufam,"Arial Narrow",Arial,sans-serif}
.top{display:flex;align-items:center;gap:12px}
.mark{display:block;flex:none}
header p{margin:6px 0 0;color:#CDBAB0;font-size:14px}
footer a{color:var(--garnet)}
main{max-width:760px;margin:0 auto;padding:16px 16px 40px}
label{display:block;font-weight:600;font-size:14px;margin:4px 0 6px}
input{width:100%;font:inherit;padding:10px 12px;border:1px solid var(--rule);border-radius:0;background:#fff;color:var(--ink)}
input:focus{outline:2px solid var(--ink);outline-offset:2px}
ol{list-style:none;margin:16px 0 0;padding:0}
li{background:#fff;border:1px solid var(--hair);border-left:0;border-right:0;padding:12px 14px;margin:0 0 -1px}
.t{font-weight:600;overflow-wrap:anywhere}
.t a{color:var(--garnet);text-decoration:underline}
.m{color:var(--muted);font-size:14px;margin-top:2px;overflow-wrap:anywhere}
.v{display:inline-block;margin-top:6px;font-weight:600;font-size:14px;padding:1px 0;border-bottom:3px solid transparent}
.v.decided{border-bottom-color:var(--gold)}
.v.new{color:var(--muted)}
.v.bad{color:#B3261E}
.note{font-size:14px;margin-top:2px;overflow-wrap:anywhere}
.read{font-size:14px;margin-top:4px}
.read a{color:var(--garnet)}
.why{font-size:14px;margin-top:2px;overflow-wrap:anywhere}
.empty{color:var(--muted);margin-top:16px}
footer{color:var(--muted);font-size:13px;margin-top:24px}
[hidden]{display:none}
"""

SCRIPT = """
(function(){var q=document.getElementById('q'),items=[].slice.call(document.querySelectorAll('li')),
n=document.getElementById('none');document.getElementById('find').hidden=false;
q.addEventListener('input',function(){var w=q.value.toLowerCase().trim(),shown=0;
items.forEach(function(li){var ok=!w||li.textContent.toLowerCase().indexOf(w)>-1;li.hidden=!ok;if(ok)shown++;});
n.hidden=shown>0;});})();
"""


def _e(s) -> str:
    return html.escape(one_line(s), quote=True)


def _safe_url(u: str) -> str:
    u = one_line(u)
    return u if re.match(r"https?://[^\s\"'<>]+$", u) else ""


def _local(rel: str) -> str:
    return html.escape(urllib.parse.quote(rel), quote=True)


def _made(cfg: Config | None, name: str) -> str:
    """The file a session made, as a link when it is really there: in the adopted folder, or a
    path inside the captures folder such as adopted/a-skill/SKILL.md. Anything else is text."""
    name = one_line(name)
    rel = name.replace("\\", "/").lstrip("./")
    if cfg is not None and rel and ".." not in rel.split("/") and ":" not in rel:
        for cand in (f"adopted/{rel}", rel):
            p = cfg.captures_root / cand
            try:
                if p.is_file() and p.resolve().is_relative_to(cfg.captures_root.resolve()):
                    return f'<a href="{_local(cand)}">{_e(name)}</a>'
            except OSError:
                pass
    return _e(name)


def where_it_stands(j: dict, cfg: Config | None = None) -> tuple[str, str, str]:
    """(css class, the words, one more line) for one item."""
    st = j.get("state")
    if st in ("ready", "capturing"):
        return "new", "In progress", ""
    if st == "failed":
        return "bad", "Failed", one_line(j.get("reason")) + (". It will be tried again by itself" if j.get("next_try") else "")
    v = j.get("verdict") or "new"
    if v == "new" or j.get("due"):
        extra = f"Back from parking ({one_line(j.get('park_until'))})" if j.get("due") else ""
        return "new", "Waiting to be decided", extra
    word = packet.decision_word(j)
    when = uk_date(j.get("verdict_date") or "")
    head = word + (f" {when}" if when else "")
    kind = packet.adopt_as_of(j)
    reason = one_line(j.get("verdict_reason"))
    if v == "adopt" and kind == "reference":
        line = " · ".join(_e(x) for x in (j.get("adopted_to"), reason) if one_line(x))
    elif v == "adopt":
        made = _made(cfg, j.get("adopted_to") or "") if one_line(j.get("adopted_to")) else "nothing made yet"
        line = " · ".join(x for x in (made, _e(reason)) if x)
    elif v == "park":
        line = " · ".join(_e(x) for x in ((f"until {one_line(j.get('park_until'))}" if one_line(j.get("park_until")) else ""), reason) if x)
    else:
        line = _e(reason)
    return "decided", head, line


def render(d: dict, cfg: Config | None = None) -> str:
    items = []
    jobs = sorted(d["jobs"], key=lambda j: j["times"].get("captured") or j["times"].get("delivered")
                  or j["times"].get("ready") or "", reverse=True)
    for j in jobs:
        url = _safe_url(j.get("url") or "")
        name = packet.shown(j.get("title") or "") or j.get("url") or ""
        title = f'<a href="{html.escape(url, quote=True)}" rel="noopener noreferrer">{_e(name)}</a>' if url else _e(name)
        when = j["times"].get("captured") or j["times"].get("delivered") or j["times"].get("ready") or ""
        src = {"tiktok": "TikTok", "youtube": "YouTube", "instagram": "Instagram", "facebook": "Facebook", "x": "X",
               "linkedin": "LinkedIn", "web": "Web page", "image": "Screenshot"}.get(j.get("source") or "", j.get("source") or "")
        meta = " · ".join(x for x in (_e(src), f'<bdi>{_e(j["author"])}</bdi>' if one_line(j.get("author")) else "", _e(uk_date(when)) if when else "") if x)
        note = f'<div class="note" dir="auto">Why you shared it: {_e(j["note"])}</div>' if one_line(j.get("note")) else ""
        read = ""
        if j.get("packet") and j["state"] in ("captured", "delivered"):
            rel = f"captures/_read/{Path(j['packet']).stem}.html"
            read = f'<div class="read"><a href="{_local(rel)}">Read the capture</a> · <a href="{_local("captures/" + j["packet"])}">its text file</a></div>'
        cls, words, line = where_it_stands(j, cfg)
        line_html = (f'<div class="why" dir="auto">{line}</div>' if cls == "decided" else
                     f'<div class="why" dir="auto">{_e(line)}</div>') if line else ""
        items.append(f'<li><div class="t" dir="auto">{title}</div><div class="m" dir="auto">{meta}</div>{note}'
                     f'<span class="v {cls}">{_e(words)}</span>{line_html}{read}</li>')
    n = len(items)
    waiting = sum(1 for j in d["jobs"] if j["state"] in ("captured", "delivered") and j.get("packet")
                  and ((j.get("verdict") or "new") == "new" or j.get("due")))
    body = "<ol>" + "".join(items) + "</ol>" if items else '<p class="empty">Nothing captured yet.</p>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; font-src data:">
<meta name="referrer" content="no-referrer">
<title>SMS history</title>{look.icon()}<style>{look.fonts()}{STYLE}</style></head><body>
<header><div class="top">{look.mark()}<h1>Your captures</h1></div><p>{n} {'capture' if n == 1 else 'captures'}, newest first. {waiting} waiting to be decided. Social Media Salvager rewrites this page after every capture, failure and decision.</p></header>
<main><div id="find" hidden><label for="q">Search</label><input id="q" type="search" autocomplete="off" placeholder="A word from a title, a creator or a decision"></div>
<p class="empty" id="none" hidden>Nothing matches.</p>
{body}
<footer>Social Media Salvager {VERSION}. This page reads nothing from the internet; the links open the original posts. {look.MADE_BY}</footer></main>
<script>{SCRIPT}</script></body></html>
"""


def write(cfg: Config, d: dict | None = None) -> bool:
    """Rewrite history.html when what it shows has changed. True when it was written."""
    page = render(d if d is not None else store.read(), cfg)
    path = cfg.captures_root / "history.html"
    try:
        if path.exists() and path.read_text(encoding="utf-8") == page:
            return False
    except OSError:
        pass
    store.write_text(path, page)
    return True
