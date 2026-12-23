"""A readable page for each capture: captures/_read/<packet name>.html.

It opens straight from the folder, with SMS closed, on a computer or in a phone's file preview.
It is built only from the packet SMS wrote, line by line, and every piece of text is escaped. No
script, nothing fetched from outside: the page's own rules allow only the stills beside it."""
from __future__ import annotations

import html
import re
import urllib.parse
from pathlib import Path

from . import look, packet, store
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
.top{display:flex;align-items:flex-start;gap:12px}
.mark{display:block;flex:none}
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

# Images only from the folder beside this page, fonts only from inside it; no scripts, no styles from elsewhere, no requests.
CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' file: data:; font-src data:"


def _e(s: str) -> str:
    return html.escape(s or "", quote=True)


def _link(url: str, label: str = "") -> str:
    u = packet.one_line(url)
    if re.match(r"https?://[^\s\"'<>]+$", u):
        return f'<a href="{_e(u)}" rel="noopener noreferrer">{_e(label or u)}</a>'
    return _e(label or u)


def _still(rel: str) -> str:
    """The path of a still SMS kept in _media, or empty for anything else."""
    rel = urllib.parse.unquote(rel)
    ok = rel.startswith("_media/") and ".." not in re.split(r"[/\\]", rel) and rel.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
    return rel if ok else ""


STILL = re.compile(r"!\[\]\(([^)\s]+)\)")


def stills(text: str) -> list[str]:
    """The stills a capture shows, in order: the local page serves them by number, never by name."""
    parts = packet.split(text)
    found = (STILL.fullmatch(x.strip()) for x in (parts[1] if parts else "").split("\n"))
    return [rel for rel in (_still(m.group(1)) for m in found if m) if rel]


def _plain(lines: list[str]) -> str:
    """A web page's text without its markdown marks, escaped. Links become their words (every link
    is listed further down); headings are bold; code is left as it was written."""
    out, code = [], False
    for x in lines:
        if x.strip().startswith("```"):
            code = not code
            continue
        if code:
            out.append(_e(x))
            continue
        x = re.sub(r"!\[[^\]]*\]\([^)\s]*(?:\s[^)]*)?\)", "", x)
        x = re.sub(r"\[([^\]]+)\]\([^)\s]+(?:\s[^)]*)?\)", r"\1", x)
        x = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", x)
        x = re.sub(r"(?<![\w*])\*(?=[^\s*])([^*]+)(?<=\S)\*(?![\w*])", r"\1", x)
        x = re.sub(r"`([^`]+)`", r"\1", re.sub(r"^\s*>\s?", "", x))
        m = re.match(r"#{1,6}\s+(.*)", x)
        out.append(f"<b>{_e(m.group(1))}</b>" if m else _e(x))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


def body_html(body: str, served: str = "", markdown: bool = False) -> str:
    """The packet's text below its fields, as HTML. Lines that start with > came from the internet:
    they are joined into a block and shown as text only. served: the address on the local page that
    the stills hang under; empty for the file in the captures folder. markdown: the text is a web page's."""
    out, quote, stills, n = [], [], [], 0

    def flush():
        if quote:
            out.append('<div class="q" dir="auto">' + (_plain(quote) if markdown else _e("\n".join(quote))) + "</div>")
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
        m = STILL.fullmatch(line.strip())
        if m:
            if quote:
                flush()
            rel = _still(m.group(1))
            if rel:
                src = f"{served}/{n}" if served else urllib.parse.quote("../" + rel)
                stills.append(f'<img src="{_e(src)}" alt="" loading="lazy">')
                n += 1
            continue
        flush()
        s = line.strip()
        if not s or s == "---" or s == packet.FOOTER:       # the footer has the maker's line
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
                ok = not served and rel.startswith("_media/") and ".." not in re.split(r"[/\\]", rel)
                item_html = f'<a href="{_e(urllib.parse.quote("../" + rel))}">{_e(m.group(1))}</a>' if ok else _e(m.group(1))
            else:
                item_html = _e(item)
            if out and out[-1].endswith("</ul>"):
                out[-1] = out[-1][:-5] + f"<li dir=\"auto\">{item_html}</li></ul>"
            else:
                out.append(f'<ul><li dir="auto">{item_html}</li></ul>')
        elif s.startswith("*Everything quoted below"):      # that wording is for the AI; here there are boxes
            out.append('<p class="note">Everything in the boxes came from the original post.</p>')
        elif s.startswith("*") and s.endswith("*") and not s.startswith("**"):
            out.append(f'<p class="note">{_e(s.strip("*"))}</p>')
        else:
            out.append(f'<p dir="auto">{_e(re.sub(r"[*]{2}", "", s))}</p>')
    flush()
    return "\n".join(out)


def render(text: str, served: str = "") -> str:
    """served: this page's address on the local page (/read/<key>); empty for the file people keep."""
    f = packet.fields(text)
    parts = packet.split(text)
    body = parts[1] if parts else ""
    title = packet.shown(packet.headline(str(f.get("title", "")), "") or packet.one_line(re.search(r"^# (.*)$", body, re.M).group(1)
                                                                           if re.search(r"^# (.*)$", body, re.M) else ""))
    src = SOURCES.get(str(f.get("source", "")), str(f.get("source", "")))
    meta = " · ".join(x for x in (_e(src), f'<bdi>{_e(str(f["author"]))}</bdi>' if f.get("author") else "",
                                  _e(packet.uk_date(str(f.get("captured", ""))))) if x)
    original = _link(str(f.get("url", "")), "the original post")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="no-referrer">
<title>{_e(title or 'Capture')}</title>{look.icon()}<style>{look.fonts()}{STYLE}</style></head><body>
<header><div class="top">{look.mark()}<h1 dir="auto">{_e(title or 'Capture')}</h1></div><p>{meta}{' · ' if meta else ''}{original}</p></header>
<main>
{body_html(body, served, f.get("kind") in ("page", "post"))}
<footer>Captured with Social Media Salvager. This page reads nothing from the internet; the links open the original post.
<a href="{'/' if served else '../../history.html'}">All captures</a>. {look.MADE_BY}</footer>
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
    """Readable pages for captures that have none yet, and for all of them after a change of look."""
    mark = store.state_dir() / "reading-look"
    old = not mark.exists() or mark.read_text(encoding="utf-8") != look.LOOK
    for n in names:
        if n and (old or not path_for(cfg, n).exists()):
            write(cfg, n)
    if old:
        store.write_text(mark, look.LOOK)
