"""history.html: one self-contained page in the captures folder that lists every capture and its
verdict, newest first. Plain HTML that reads with scripts off (a phone's file preview); a small
script adds the search box where scripts run. No server, no outside requests. Everything that
came from the internet is escaped."""
from __future__ import annotations

import html
import re

from . import VERSION, store
from .config import Config
from .packet import one_line, uk_date

VERDICT_WORDS = {"adopt": "Adopted", "park": "Parked", "drop": "Dropped", "new": "Still new"}

STYLE = """
:root{--ox:#661A22;--deep:#421116;--bone:#F1ECE4;--porc:#F4F3F0;--ink:#2A2324;--muted:#6C6260;
--hair:#B9AEAA;--rule:#857672;--gold:#D9A842;--golddk:#8E6A22;--garnet:#9B2C33;--stone:#E6DED6}
*{box-sizing:border-box}
body{margin:0;background:var(--porc);color:var(--ink);
font:16px/1.55 "IBM Plex Sans","IBM Plex Sans Arabic","Segoe UI",Roboto,Arial,sans-serif}
header{background:var(--ox);color:var(--bone);padding:20px 20px 18px}
header h1{margin:0;font:700 26px/1.1 Kufam,"Arial Narrow",Arial,sans-serif}
header p{margin:6px 0 0;color:#CDBAB0;font-size:14px}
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


def rows(d: dict) -> list[dict]:
    out = []
    for j in d["jobs"]:
        if not j.get("packet") or j["state"] not in ("captured", "delivered"):
            continue
        when = j["times"].get("captured") or j["times"].get("delivered") or ""
        out.append({"title": j.get("title") or j.get("url") or "", "url": j.get("url") or "",
                    "source": j.get("source") or "", "author": j.get("author") or "", "when": when,
                    "verdict": j.get("verdict") or "new", "reason": j.get("verdict_reason") or "",
                    "where": j.get("adopted_to") or j.get("park_until") or "",
                    "when_decided": j.get("verdict_date") or ""})
    return sorted(out, key=lambda r: r["when"], reverse=True)


def render(d: dict) -> str:
    items = []
    for r in rows(d):
        url = _safe_url(r["url"])
        title = f'<a href="{html.escape(url, quote=True)}" rel="noopener noreferrer">{_e(r["title"])}</a>' \
            if url else _e(r["title"])
        meta = " · ".join(x for x in (_e(r["source"]), _e(r["author"]),
                                      _e(uk_date(r["when"])) if r["when"] else "") if x)
        v = r["verdict"] if r["verdict"] in VERDICT_WORDS else "new"
        verdict = f'<span class="v {"new" if v == "new" else "decided"}">{VERDICT_WORDS[v]}' \
                  + (f' {_e(uk_date(r["when_decided"]))}' if v != "new" and r["when_decided"] else "") + "</span>"
        why = ""
        if v != "new" and (r["reason"] or r["where"]):
            why = '<div class="why" dir="auto">' + " · ".join(_e(x) for x in (r["where"], r["reason"]) if x) + "</div>"
        items.append(f'<li><div class="t" dir="auto">{title}</div><div class="m" dir="auto">{meta}</div>{verdict}{why}</li>')
    n = len(items)
    body = "<ol>" + "".join(items) + "</ol>" if items else '<p class="empty">Nothing captured yet.</p>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'none'">
<meta name="referrer" content="no-referrer">
<title>SMS history</title><style>{STYLE}</style></head><body>
<header><h1>Your captures</h1><p>{n} {'capture' if n == 1 else 'captures'}, newest first. Social Media Salvager rewrites this page after every capture and verdict.</p></header>
<main><div id="find" hidden><label for="q">Search</label><input id="q" type="search" autocomplete="off" placeholder="A word from a title, a creator or a verdict"></div>
<p class="empty" id="none" hidden>Nothing matches.</p>
{body}
<footer>Social Media Salvager {VERSION}. This page reads nothing from the internet; the links open the original posts.</footer></main>
<script>{SCRIPT}</script></body></html>
"""


def write(cfg: Config, d: dict | None = None) -> bool:
    """Rewrite history.html when what it shows has changed. True when it was written."""
    page = render(d if d is not None else store.read())
    path = cfg.captures_root / "history.html"
    try:
        if path.exists() and path.read_text(encoding="utf-8") == page:
            return False
    except OSError:
        pass
    store.write_text(path, page)
    return True
