"""Web pages, articles and public LinkedIn posts: the readable text, through Defuddle.
A page that only builds itself in a browser is opened in the installed Chrome or Edge, unseen."""
from __future__ import annotations

import html
import json
import re
import subprocess
import tempfile
from pathlib import Path

from .config import Config, find_tool, run_tool
from .media import CaptureError, language_label
from .packet import Capture, one_line
from .sources import BROWSER_UA, host_of, page_links

MIN_WORDS = 25
MAX_CHARS = 60000
LOGIN_RE = re.compile(r"sign ?in|sign up|join linkedin|log ?in|just a moment|access denied", re.I)
LINKEDIN_CHROME_RE = re.compile(r"\[([^\]]*)\]\(https?://(?:[\w-]+\.)?linkedin\.com/(?:signup|login|uas|"
                                r"authwall|checkpoint)[^)]*\)", re.I)


def defuddle(target: str, cfg: Config) -> dict:
    node, js = find_tool("node", cfg), find_tool("defuddle", cfg)
    if not node or not js:
        raise CaptureError("the page reader is missing; run the installer again")
    try:
        r = run_tool([node, js, "parse", target, "--json", "--markdown", "-u", BROWSER_UA],
                     text=True, encoding="utf-8", errors="replace", timeout=90)
    except subprocess.TimeoutExpired:
        raise CaptureError("the page took too long to answer", transient=True) from None
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise CaptureError("the page could not be read", one_line(r.stderr or r.stdout, 200) or "no output") from None


def rendered(url: str, cfg: Config) -> dict:
    exe = find_tool("chrome", cfg)
    if not exe:
        raise CaptureError("this page needs a browser, and no Chrome or Edge was found")
    with tempfile.TemporaryDirectory(prefix="sms-page-", ignore_cleanup_errors=True) as tmp:
        try:
            r = run_tool([exe, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/profile",
                          "--no-first-run", "--virtual-time-budget=15000", "--window-size=1440,900",
                          f"--user-agent={BROWSER_UA}", "--dump-dom", url], timeout=120)
        except subprocess.TimeoutExpired:
            raise CaptureError("the page took too long to open in a browser", transient=True) from None
        text = r.stdout.decode("utf-8", errors="replace")
        if "<" not in text:
            raise CaptureError("the browser gave back an empty page")
        base = f'<base href="{html.escape(url, quote=True)}">'       # so relative links keep their site
        text, n = re.subn(r"<head[^>]*>", lambda m: m.group(0) + base, text, count=1, flags=re.I)
        page = Path(tmp) / "page.html"
        page.write_text(text if n else base + text, encoding="utf-8")
        return defuddle(str(page), cfg)


def _words(d: dict) -> int:
    return len(re.findall(r"\w+", re.sub(r"\[[^\]]*\]\([^)]*\)|<[^>]+>", " ", d.get("content") or "")))


def capture_page(url: str, source: str, kind: str, cfg: Config, least: int = MIN_WORDS) -> Capture:
    """least: fewer words than this means the page did not really open. url is already resolved. Raises CaptureError with a plain reason when there is nothing to read."""
    d, first_error, through = {}, None, ""
    try:
        d = defuddle(url, cfg)
    except CaptureError as e:
        if "missing" in e.reason:
            raise
        first_error = e
    blocked = bool(LOGIN_RE.search(d.get("title") or ""))
    if _words(d) < least or blocked:
        if source == "linkedin":
            raise CaptureError("LinkedIn did not show this post without a login; save a screenshot of it in the drop folder")
        try:
            d2 = rendered(url, cfg)
            if _words(d2) > _words(d):
                d, through = d2, ", opened in a browser"
        except CaptureError as e:
            first_error = first_error or e
        if _words(d) < least:
            if first_error and first_error.transient:
                raise first_error
            raise CaptureError("the page shows no readable text without a login or a click",
                               first_error.detail if first_error else f"{_words(d)} words found")
        if LOGIN_RE.search(d.get("title") or ""):
            raise CaptureError("the page asks for a login", one_line(d.get("title"), 100))

    text = LINKEDIN_CHROME_RE.sub(r"\1", (d.get("content") or "").strip())
    if source == "linkedin":                    # below the post come other people's posts
        text = re.split(r"^#+ (?:More Relevant Posts|Explore content categories)\s*$", text, maxsplit=1, flags=re.M | re.I)[0].rstrip()
    host = host_of(url)
    pub = str(d.get("published") or "")[:10]
    c = Capture(url=url, source=source, kind=kind,
                title=one_line(d.get("title")), author=one_line(d.get("author")) or host,
                published=pub if re.fullmatch(r"\d{4}-\d{2}-\d{2}", pub) else "",
                thumbnail=d.get("image") if str(d.get("image") or "").startswith("http") else "",
                links=[("Page", label, u) for label, u in page_links(text, host)],
                language=language_label(text, ""), got=[("post text" if kind == "post" else "page text") + through])
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS]
        c.missing.append(f"the page text after {MAX_CHARS:,} characters")
    c.text = text
    if c.links:
        c.got.append("links")
    return c
