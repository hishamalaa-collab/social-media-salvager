"""Links: what kind of thing a link is, its stable capture ID, and the links inside a text."""
from __future__ import annotations

import hashlib
import html
import re
import urllib.parse
import urllib.request

# Stops at brackets, so a markdown link [text](url) gives a clean URL.
URL_RE = re.compile(r"https?://[^\s<>()\[\]{}\"'|]+", re.I)
VIDEO_HOSTS = {"tiktok.com": "tiktok", "youtube.com": "youtube", "youtu.be": "youtube",
               "instagram.com": "instagram", "facebook.com": "facebook", "fb.watch": "facebook",
               "x.com": "x", "twitter.com": "x"}
LINKEDIN_HOSTS = ("linkedin.com", "lnkd.in")
SHORT_HOSTS = ("lnkd.in", "bit.ly", "t.co", "tinyurl.com", "buff.ly", "share.google", "ow.ly")
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
# Full URLs, or bare link-shaped domains such as linktr.ee/name. Stops at spaces, brackets,
# quotes and Arabic letters, which captions often run straight up against a link.
LINK_RE = re.compile(r"(?:https?://|\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|ai|co|me|ee|ly|gg|app|dev|to)/)"
                     r"[^\s<>()\[\]{}\"'؀-ۿ]*", re.I)
# A post that talks about a link in its comments or bio is promising one.
PROMISE_RE = re.compile(r"\blinks?\b[^.\n]{0,40}\b(?:comments?|bio|description)\b|"
                        r"\b(?:comments?|bio|description)\b[^.\n]{0,40}\blinks?\b|"
                        r"(?:رابط|لينك)[^.\n]{0,40}(?:تعليق|البايو|الوصف)", re.I)
TRACKING = ("r", "si", "s", "ref", "fbclid", "igsh", "igshid", "rcm", "gclid", "feature")


def host_of(url: str) -> str:
    try:
        h = (urllib.parse.urlparse(url).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def _is(host: str, suffix: str) -> bool:
    return host == suffix or host.endswith("." + suffix)


def first_url(text: str) -> str | None:
    m = URL_RE.search(text or "")
    if not m:
        return None
    url = m.group(0).rstrip(".,;:!?…")
    return url if host_of(url) else None


def classify(url: str) -> tuple[str, str]:
    """(source, kind) from the link alone."""
    h = host_of(url)
    for suffix, src in VIDEO_HOSTS.items():
        if _is(h, suffix):
            return src, "video"
    if any(_is(h, s) for s in LINKEDIN_HOSTS):
        return "linkedin", "post"
    return "web", "page"


ID_PATTERNS = {
    "tiktok": (r"tiktok\.com/.*?/(?:video|photo)/(\d+)",),
    "youtube": (r"youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/|embed/)([\w-]{11})", r"youtu\.be/([\w-]{11})"),
    "instagram": (r"instagram\.com/(?:[\w.]+/)?(?:p|reel|reels|tv)/([\w-]+)",),
    "x": (r"(?:x|twitter)\.com/[^/]+/status(?:es)?/(\d+)",),
    "facebook": (r"facebook\.com/(?:reel|[^/]+/videos(?:/[^/?]+)?)/(\d+)", r"facebook\.com/watch/?\?(?:.*&)?v=(\d+)"),
    "linkedin": (r"linkedin\.com/.*?(?:activity|ugcPost|share)[-:](\d{10,})",),
}


def platform_id(url: str) -> str | None:
    """The platform's own post ID, when the link carries it."""
    src = classify(url)[0]
    for pat in ID_PATTERNS.get(src, ()):
        m = re.search(pat, urllib.parse.unquote(url), re.I)
        if m:
            return f"{src}:{m.group(1)}"
    return None


def clean_url(url: str) -> str:
    """The link without its tracking parts. Some, such as LinkedIn's rcm, identify the person who shared it."""
    p = urllib.parse.urlsplit(url)
    if not p.query:
        return url
    kept = [x for x in p.query.split("&") if (k := x.split("=", 1)[0].lower()) and
            not k.startswith(("utm_", "hsa_", "gad_")) and k not in TRACKING and k not in ("_r", "_t")]
    return urllib.parse.urlunsplit(p._replace(query="&".join(kept)))


def normal_url(url: str) -> str:
    p = urllib.parse.urlparse(clean_url(url))
    q = sorted(urllib.parse.parse_qsl(p.query))
    return host_of(url) + p.path.rstrip("/") + ("?" + urllib.parse.urlencode(q) if q else "")


def capture_id(url: str) -> str:
    """The same post always gives the same ID, however the link was decorated."""
    return platform_id(url) or f"{classify(url)[0]}:{hashlib.sha256(normal_url(url).encode()).hexdigest()[:12]}"


def resolve_url(url: str) -> str:
    """Follow a short or share link to where it leads; the link as given if that fails."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            final = r.geturl() or url
            if host_of(final) == "lnkd.in":    # a "leaving LinkedIn" page, not a redirect
                m = re.search(r'data-tracking-control-name="external_url_click"[^>]*href="([^"]+)"',
                              r.read(200000).decode("utf-8", "replace"))
                if m:
                    final = html.unescape(m.group(1))
            return final if final.startswith(("http://", "https://")) else url
    except Exception:
        return url


def find_links(text: str) -> list[str]:
    out = []
    for m in LINK_RE.finditer(text or ""):
        url = m.group(0).rstrip(".,;:!?…")
        if url not in out:
            out.append(url)
    return out


def _unwrap(url: str) -> str:
    """LinkedIn wraps outside links in linkedin.com/redir/redirect?url=...: take the target."""
    if "/redir/redirect" in url:
        return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query)).get("url") or url
    return url


def page_links(text: str, own_host: str, limit: int = 25) -> list[tuple[str, str]]:
    """(label, url) for every link in a page's markdown that leads off the site."""
    out, seen = [], set()
    for label, url in re.findall(r"\[([^\]]*)\]\((https?://[^)\s]+)\)", text or ""):
        url = _unwrap(url)
        h = host_of(url)
        if h == own_host or url in seen or re.search(r"\.(?:png|jpe?g|gif|webp|svg)(?:\?|$)", url, re.I):
            continue
        seen.add(url)
        label = re.sub(r"\s+", " ", label).strip()[:80]
        if "://" not in label and label.lower().rstrip("/") == h:    # a word auto-linked as a host
            continue
        out.append(("" if label == url else label, url))
    for url in find_links(re.sub(r"\[[^\]]*\]\([^)]*\)", " ", text or "")):
        if url not in seen and url.startswith("http") and host_of(url) != own_host:
            seen.add(url)
            out.append(("", url))
    out = out[:limit]
    for i, (label, url) in enumerate(out[:15]):
        if host_of(url) in SHORT_HOSTS:
            final = resolve_url(url)
            if final != url and "linkedin.com/safety" not in final:
                out[i] = (label or url, final)
    return out
