"""A readable page for each capture: captures/_read/<packet name>.html.

It opens straight from the folder, with SMS closed, on a computer or in a phone's file preview.
It is built only from the packet SMS wrote, line by line, and every piece of text is escaped. No
script, nothing fetched from outside: the page's own rules allow only the stills beside it."""
from __future__ import annotations

import html
import re
import urllib.parse
from pathlib import Path

from . import packet, store
from .config import Config

READ_DIR = "_read"
SOURCES = {"tiktok": "TikTok", "youtube": "YouTube", "instagram": "Instagram", "facebook": "Facebook", "x": "X",
           "linkedin": "LinkedIn", "web": "Web page", "image": "Screenshot"}

STYLE = """
:root{--ox:#661A22;--bone:#F1ECE4;--porc:#F4F3F0;--ink:#2A2324;--muted:#6C6260;--hair:#B9AEAA;--rule:#857672;--garnet:#9B2C33}
*{box-sizing:border-box}
body{margin:0;background:var(--porc);color:var(--ink);
font:16px/1.6 "IBM Plex Sans","IBM Plex Sans Arabic","Segoe UI",Roboto,Arial,sans-serif}
header{background:var(--ox);color:var(--bone);padding:20px}
header h1{margin:0;font:700 24px/1.15 Kufam,"Arial Narrow",Arial,sans-serif;overflow-wrap:anywhere}
header p{margin:6px 0 0;color:#CDBAB0;font-size:14px;overflow-wrap:anywhere}
header a{color:var(--bone)}
main{max-width:760px;margin:0 auto;padding:8px 16px 40px}
h2{font-size:14px;font-weight:600;line-height:1.3;letter-spacing:.1em;text-transform:uppercase;color:var(--ox);margin:28px 0 8px;
border-bottom:2px solid var(--ox);padding-bottom:4px}
p{margin:8px 0;overflow-wrap:anywhere}
.q{background:#fff;border:1px solid var(--hair);padding:12px 14px;white-space:pre-wrap;overflow-wrap:anywhere;unicode-bidi:plaintext}
.note{font-size:14px;color:var(--muted)}
ul{margin:8px 0;padding-left:20px}
li{overflow-wrap:anywhere}
a{color:var(--garnet)}
.stills{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px}
.stills img{width:100%;height:auto;border:1px solid var(--hair);background:#fff}
footer{color:var(--muted);font-size:13px;margin-top:28px}
"""

# Images only from the folder beside this page; no scripts, no styles from elsewhere, no requests.
CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' file:"


def _e(s: str) -> str:
    return html.escape(s or "", quote=True)


def _link(url: str, label: str = "") -> str:
    u = packet.one_line(url)
    if re.match(r"https?://[^\s\"'<>]+$", u):
        return f'<a href="{_e(u)}" rel="noopener noreferrer">{_e(label or u)}</a>'
    return _e(label or u)


def _image(rel: str) -> str:
    """Only stills SMS kept in _media, addressed from the _read folder; anything else is dropped."""
    rel = urllib.parse.unquote(rel)
    if not rel.startswith("_media/") or ".." in rel.split("/") or not rel.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        return ""
    return f'<img src="{_e(urllib.parse.quote("../" + rel))}" alt="" loading="lazy">'


def body_html(body: str) -> str:
    """The packet's text below its fields, as HTML. Lines that start with > came from the internet:
    they are joined into a block and shown as text only."""
    out, quote, stills = [], [], []

    def flush():
        if quote:
            out.append('<div class="q" dir="auto">' + _e("\n".join(quote)) + "</div>")
            quote.clear()
        if stills:
            out.append('<div class="stills">' + "".join(stills) + "</div>")
            stills.clear()

    lines = body.replace("\r\n", "\n").split("\n")
    for line in lines:
        if line.startswith(">"):
            if stills:
                flush()
            quote.append(line[2:] if line.startswith("> ") else line[1:])
            continue
        m = re.fullmatch(r"!\[\]\(([^)\s]+)\)", line.strip())
        if m:
            if quote:
                flush()
            img = _image(m.group(1))
            if img:
                stills.append(img)
            continue
        flush()
        s = line.strip()
        if not s or s == "---":
            continue
        if s.startswith("# "):
            continue                                    # the title is in the header
        if s.startswith("## "):
            out.append(f"<h2>{_e(s[3:])}</h2>")
        elif s.startswith("- "):
            item = s[2:]
            m = re.fullmatch(r"\[([^\]]*)\]\(([^)\s]+)\)", item)
            if m:                                       # a kept video or file beside the stills
                rel = urllib.parse.unquote(m.group(2))
                ok = rel.startswith("_media/") and ".." not in rel.split("/")
                item_html = f'<a href="{_e(urllib.parse.quote("../" + rel))}">{_e(m.group(1))}</a>' if ok else _e(m.group(1))
            else:
                item_html = _e(item)
            if out and out[-1].endswith("</ul>"):
                out[-1] = out[-1][:-5] + f"<li dir=\"auto\">{item_html}</li></ul>"
            else:
                out.append(f'<ul><li dir="auto">{item_html}</li></ul>')
        elif s.startswith("*") and s.endswith("*") and not s.startswith("**"):
            out.append(f'<p class="note">{_e(s.strip("*"))}</p>')
        else:
            out.append(f'<p dir="auto">{_e(re.sub(r"[*]{2}", "", s))}</p>')
    flush()
    return "\n".join(out)


def render(text: str) -> str:
    f = packet.fields(text)
    parts = packet.split(text)
    body = parts[1] if parts else ""
    title = packet.headline(str(f.get("title", "")), "") or packet.one_line(re.search(r"^# (.*)$", body, re.M).group(1)
                                                                           if re.search(r"^# (.*)$", body, re.M) else "")
    src = SOURCES.get(str(f.get("source", "")), str(f.get("source", "")))
    meta = " · ".join(x for x in (_e(src), _e(str(f.get("author", ""))),
                                  _e(packet.uk_date(str(f.get("captured", ""))))) if x)
    original = _link(str(f.get("url", "")), "the original post")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="no-referrer">
<title>{_e(title or 'Capture')}</title><style>{STYLE}</style></head><body>
<header><h1 dir="auto">{_e(title or 'Capture')}</h1><p>{meta}{' · ' if meta else ''}{original}</p></header>
<main>
{body_html(body)}
<footer>Captured with Social Media Salvager. This page reads nothing from the internet; the links open the original post.
<a href="../../history.html">All captures</a></footer>
</main></body></html>
"""


def path_for(cfg: Config, packet_name: str) -> Path:
    return cfg.packets / READ_DIR / (Path(packet_name).stem + ".html")


def write(cfg: Config, packet_name: str) -> Path | None:
    """Write (or refresh) the readable page for one packet. None when the packet is not there."""
    src = cfg.packets / packet_name
    try:
        text = src.read_text(encoding="utf-8-sig")
    except OSError:
        return None
    if not packet.fields(text):
        return None
    page = render(text)
    out = path_for(cfg, packet_name)
    try:
        if out.exists() and out.read_text(encoding="utf-8") == page:
            return out
    except OSError:
        pass
    store.write_text(out, page)
    return out


def write_missing(cfg: Config, names: list[str]):
    """Readable pages for packets that have none yet (captures made before this version)."""
    for n in names:
        if n and not path_for(cfg, n).exists():
            write(cfg, n)
