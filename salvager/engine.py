"""The engine: take new links and screenshots in, capture each one, hand it over, and pick up
verdicts. Plain script from start to end; no model is called anywhere in it."""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import shutil
import tempfile
import time
from pathlib import Path

from . import config, media, packet, pages, sources, store
from .config import Config
from .media import CaptureError
from .packet import Capture

IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp")
UNREADABLE_IMAGES = (".heic", ".heif", ".gif")
RETRY_AFTER_MIN = (10, 60, 360)         # a network failure is tried again by itself, three times
INBOX_HEADER = """# SMS inbox

One link per line. Add a note after a bar: `https://example.com/post | why I saved this`
Social Media Salvager only reads this file, so your phone and your computer can both add to it.

"""


def log(line: str):
    p = store.state_dir() / "log.txt"
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.stat().st_size > 1_000_000:
        store.replace_file(p, p.with_name("log.old.txt"))
    with p.open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {packet.one_line(line, 500)}\n")


def make_folders(cfg: Config):
    for d in (cfg.captures_root, cfg.packets, cfg.drop):
        d.mkdir(parents=True, exist_ok=True)
    if not cfg.inbox.exists():
        store.write_text(cfg.inbox, INBOX_HEADER)


# ------------------------------------------------------------------ taking things in

def add_link(d: dict, url: str, note: str, via: str) -> tuple[dict, bool]:
    """Put a link in the queue. (job, True) when it is new, (the earlier job, False) when not."""
    cid = sources.capture_id(url)
    cid = d["aliases"].get(cid, cid)
    for j in d["jobs"]:
        if j["id"] == cid:
            if j["state"] == "failed":          # sharing it again is a wish to try again
                j.update(state="ready", attempts=0, next_try="", reason="", detail="", note=note or j["note"])
                j["times"]["ready"] = store.now()
                return j, True
            return j, False
    url = sources.clean_url(url)
    src, kind = sources.classify(url)
    job = store.new_job(url, packet.one_line(note, 1000), via, id=cid, source=src, kind=kind)
    d["jobs"].append(job)
    return job, True


def add(url: str, note: str = "", via: str = "the command line") -> tuple[dict, bool]:
    with store.change() as d:
        return add_link(d, url, note, via)


def _read_inbox(path: Path) -> list[str]:
    raw = path.read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return raw.decode(enc, errors="replace").splitlines()


def parse_line(line: str) -> tuple[str, str] | None:
    left, _, note = line.partition("|")
    url = sources.first_url(left)
    return (url, note.strip()) if url else None


def take_in(cfg: Config, settle: float = 0):
    """New inbox lines and new images. settle: leave a file alone until it has been quiet for
    that many seconds, so a line still being typed or synced is not read half-way."""
    quiet_since = time.time() - settle
    lines = []
    if cfg.inbox.exists() and (not settle or cfg.inbox.stat().st_mtime <= quiet_since):
        lines = [x for x in _read_inbox(cfg.inbox) if "example.com/post" not in x]
    images = []
    if cfg.drop.is_dir():
        for p in sorted(cfg.drop.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_TYPES + UNREADABLE_IMAGES \
                    and p.stat().st_mtime <= time.time() - min(settle, 5) and p.stat().st_size:
                images.append((p, hashlib.sha256(p.read_bytes()).hexdigest()[:16]))
    known = store.read()
    seen = set(known["seen_lines"])
    fresh = []
    for line in lines:
        mark = hashlib.sha256(line.strip().encode()).hexdigest()[:16]
        item = parse_line(line)
        if item and mark not in seen:
            seen.add(mark)
            fresh.append((mark, *item))
    ids = {j["id"] for j in known["jobs"]}
    new_images = [(p, h) for p, h in images if f"image:{h}" not in ids]
    if not fresh and not new_images:
        return
    with store.change() as d:
        for mark, url, note in fresh:
            if mark not in d["seen_lines"]:
                d["seen_lines"].append(mark)
                add_link(d, url, note, "the inbox file")
        for p, h in new_images:
            cid = f"image:{h}"
            if any(j["id"] == cid for j in d["jobs"]):
                continue
            note_file = p.with_suffix(".txt")
            note = note_file.read_text(encoding="utf-8-sig", errors="replace") if note_file.is_file() else ""
            d["jobs"].append(store.new_job(f"file:{p.name}", packet.one_line(note, 1000), "the drop folder",
                                           id=cid, source="image", kind="image", file=str(p)))


def adopt_existing(cfg: Config):
    """Packets already in the folder but not in the queue file (a reinstall, a second machine):
    list them, so nothing is captured twice."""
    if not cfg.packets.is_dir():
        return
    known = {j["packet"] for j in store.read()["jobs"] if j["packet"]}
    found = [(p.name, packet.read_fields(p)) for p in sorted(cfg.packets.glob("*.md")) if p.name not in known]
    found = [(n, f) for n, f in found if f.get("id")]
    if not found:
        return
    with store.change() as d:
        ids = {j["id"] for j in d["jobs"]}
        for name, f in found:
            if f["id"] in ids:
                continue
            ids.add(f["id"])
            job = store.new_job(str(f.get("url", "")), str(f.get("note", "")), str(f.get("saved_via", "")),
                                id=f["id"], source=f.get("source", ""), kind=f.get("kind", ""),
                                title=f.get("title", ""), author=f.get("author", ""), packet=name,
                                incomplete=bool(f.get("incomplete")), missing=f.get("missing") or [])
            job["state"] = "delivered" if f.get("state") == "delivered" else "captured"
            job["times"] = {job["state"]: str(f.get("captured", ""))}
            d["jobs"].append(job)


# ------------------------------------------------------------------ capturing

PLAIN = [   # (what the tool said, what the person reads, worth trying again by itself)
    (r"WinError 100\d\d|WinError 110\d\d|Errno -?[238]\] (?:Temporary|Name|nodename)|getaddrinfo|Name or service not known|nodename nor servname|timed out|Connection (?:reset|refused|aborted)|"
     r"Temporary failure|Network is unreachable|Unable to connect|RemoteDisconnected|HTTP Error 5\d\d|"
     r"Too Many Requests|HTTP Error 429", "the site could not be reached just now", True),
    (r"IP address is blocked", "TikTok refused this post; it may be private, deleted or blocked where you are", False),
    (r"private|log ?in|sign ?in|cookies|authenticat|not granting access|registered users",
     "the post is private or needs a login", False),
    (r"removed|deleted|no longer available|not available|unavailable|HTTP Error 404|does not exist",
     "the post is gone or not available", False),
    (r"ffmpeg|Requested format is not available", "the video came in a form SMS could not join together", False),
    (r"Unsupported URL|No video|no video|There is no video", "no video found at this link", False),
    (r"No space left|not enough space", "the disk is full", False),
]


def plain_reason(e: Exception) -> tuple[str, str, bool]:
    """(plain reason, detail, worth another try)."""
    detail = packet.one_line(re.sub(r"\x1b\[[\d;]*m", "", str(e)), 300)
    if isinstance(e, CaptureError):
        return e.reason, packet.one_line(e.detail, 300), e.transient
    for pat, reason, again in PLAIN:
        if re.search(pat, detail, re.I):
            return reason, detail, again
    return "something unexpected went wrong", f"{type(e).__name__}: {detail}", False


class Duplicate(Exception):
    def __init__(self, cid: str):
        self.cid = cid


def _step(c: Capture, what: str, fn):
    """Run one part of a capture. If it fails, the rest goes on and the packet says what is missing."""
    try:
        return fn()
    except Exception as e:
        reason, detail, _ = plain_reason(e)
        c.missing.append(f"{what} ({reason})")
        log(f"partial: {what}: {detail or reason}")
        return None


def capture_video(url: str, src: str, work: Path, cfg: Config, check) -> Capture:
    info, file = media.fetch(url, work, cfg)
    tiktok = src == "tiktok"
    page = info.get("webpage_url") or url
    cid = sources.platform_id(url) or sources.platform_id(page) or f"{src}:{info.get('id')}"
    check(cid)
    up = info.get("upload_date") or ""
    title = (info.get("title") or "").strip()
    c = Capture(url=page, source=src, kind="video", id=cid,
                author=info.get("uploader") or info.get("channel") or info.get("uploader_id") or "",
                caption=(info.get("description") or (title if tiktok else "")).strip(),
                title="" if tiktok else title, thumbnail=info.get("thumbnail") or "",
                published=f"{up[:4]}-{up[4:6]}-{up[6:8]}" if len(up) == 8 else "",
                duration_s=float(info.get("duration") or 0), chapters=info.get("chapters") or [])
    if c.caption:
        c.got.append("caption")
    if info.get("several", 1) > 1:
        c.missing.append(f"{info['several'] - 1} more video(s) in the same post")

    said = _step(c, "transcript", lambda: media.transcribe(file, cfg))
    if said:
        text, lang, stamped, has_sound = said
        c.language = media.language_label(text or c.caption, lang)
        c.text = stamped if c.duration_s > 600 else text
        c.got.append("transcript" if text else "sound checked, no speech" if has_sound else "no sound in the video")
    if not media.can_read_text(cfg):
        c.missing.append("on-screen text (Tesseract was not found)")
    else:
        shown = _step(c, "on-screen text",
                      lambda: media.read_text(media.text_frames(file, work / "text", cfg), c.language, cfg))
        if shown is not None:
            c.onscreen = shown
            c.got.append("on-screen text" if shown else "stills checked, no text on screen")
    if cfg["media"] != "none":
        c.files = _step(c, "stills", lambda: media.keyframes(file, c.duration_s, work / "stills", c.language, cfg)) or []
        if c.files:
            c.got.append(f"{len(c.files)} stills")
        if cfg["media"] == "all":
            c.files.append(file)
            c.got.append("the video file")

    c.links = [("Caption", "", u) for u in sources.find_links(c.caption)]
    if tiktok:
        more = _step(c, "the creator's links", lambda: media.tiktok_links(info, cfg))
        if more:
            c.links += more[0]
            c.link_notes += more[1]
    if not c.links and media.promises_a_link(c.caption + "\n" + c.text):
        c.link_notes.append("The post promises a link that was not found; look for it by hand")
    if c.links:
        c.got.append("links")
    return c


def capture_image(file: Path, job: dict, work: Path, cfg: Config) -> Capture:
    if not file.is_file():
        raise CaptureError("the image is no longer in the drop folder")
    if file.suffix.lower() in UNREADABLE_IMAGES:
        raise CaptureError(f"{file.suffix.lower()} images cannot be read; save it as PNG or JPG")
    c = Capture(url=job["url"], source="image", kind="image", id=job["id"], author="screenshot",
                title=job["note"][:80] or file.stem)
    if media.can_read_text(cfg):
        c.onscreen = _step(c, "text in the image", lambda: media.read_text([file], "mixed", cfg)) or []
        c.got.append("text in the image" if c.onscreen else "image checked")
    else:
        c.missing.append("text in the image (Tesseract was not found)")
    c.language = media.language_label("\n".join(c.onscreen), "")
    c.links = [("Image", "", u) for u in sources.find_links("\n".join(c.onscreen))]
    copy = work / ("image" + file.suffix.lower())
    shutil.copy2(file, copy)                    # the image is the capture, so it is always kept
    c.files = [copy]
    c.got.append("the image")
    return c


def capture(job: dict, work: Path, cfg: Config, check) -> Capture:
    if job["kind"] == "image":
        return capture_image(Path(job.get("file", "")), job, work, cfg)
    url = job["url"]
    if not sources.platform_id(url):            # short and share links: find out where they lead
        url = sources.resolve_url(url)
    src, kind = sources.classify(url)
    if sources.platform_id(url):
        check(sources.platform_id(url))
    if kind == "video" and not (src == "tiktok" and "/photo/" in url):
        try:
            return capture_video(url, src, work, cfg, check)
        except Duplicate:
            raise
        except Exception as e:                  # a post without a video: read its words instead
            if not re.search(r"no video|Unsupported URL|There is no video", str(e), re.I):
                raise
            log(f"no video at {src} link, reading it as a page")
    was_media = kind == "video"
    c = pages.capture_page(url, src, "post" if was_media or src == "linkedin" else "page", cfg,
                           least=8 if was_media else pages.MIN_WORDS)       # a short post is still a post
    c.id = sources.capture_id(url)
    check(c.id)
    if was_media:
        c.missing.append("the pictures in the post")
    return c


def process(job: dict, cfg: Config) -> str:
    """Capture one job and write its packet. Returns one line for the person."""
    key, first_id = job["key"], job["id"]

    def check(cid: str):
        if cid == first_id:
            return
        with store.change() as d:
            d["aliases"][first_id] = cid        # the short link now leads straight to this capture
            if any(j["id"] == cid and j["key"] != key for j in d["jobs"]):
                raise_dup[0] = cid
            else:
                store.find(d, key)["id"] = cid
        if raise_dup[0]:
            raise Duplicate(cid)

    raise_dup = [""]
    store.set_state(key, "capturing", attempts=job["attempts"] + 1)
    work = Path(tempfile.mkdtemp(prefix="sms-"))
    try:
        c = capture(job, work, cfg, check)
        c.url = sources.clean_url(c.url)
        thumb = None
        if c.thumbnail.startswith(("http://", "https://")):
            try:
                thumb = media.save_thumbnail(c.thumbnail, work)
            except Exception:
                c.missing.append("thumbnail")
            c.thumbnail = ""
        captured = store.now()
        cfg.packets.mkdir(parents=True, exist_ok=True)
        path = packet.packet_path(cfg.packets, c, captured[:10])
        kept = []
        if c.files:
            dest = cfg.media / path.stem
            dest.mkdir(parents=True, exist_ok=True)
            for f in c.files:
                shutil.move(str(f), dest / f.name)
                kept.append(f"_media/{path.stem}/{f.name}")
        if thumb:
            dest = cfg.media / path.stem
            dest.mkdir(parents=True, exist_ok=True)
            shutil.move(str(thumb), dest / thumb.name)
            c.thumbnail = f"_media/{path.stem}/{thumb.name}"
        store.write_text(path, packet.render(c, job["note"], job["via"], kept, captured))
        store.set_state(key, "captured", packet=path.name, url=c.url, source=c.source, kind=c.kind,
                        title=packet.headline(c.title, c.caption), author=packet.one_line(c.author, 80),
                        incomplete=bool(c.missing), missing=c.missing, reason="", detail="", next_try="")
        if job["kind"] == "image":              # safely in the captures folder: clear it from the drop folder
            for f in (Path(job["file"]), Path(job["file"]).with_suffix(".txt")):
                f.unlink(missing_ok=True)
        log(f"captured {c.id}" + (f" (incomplete: {'; '.join(c.missing)})" if c.missing else ""))
        return f"captured{' (incomplete)' if c.missing else ''}: {path.name}"
    except Duplicate as dup:
        with store.change() as d:
            d["jobs"] = [j for j in d["jobs"] if j["key"] != key]
        log(f"already captured: {dup.cid}")
        return "already captured"
    except Exception as e:
        reason, detail, again = plain_reason(e)
        n = job["attempts"] + 1
        next_try = ""
        if again and n <= len(RETRY_AFTER_MIN):
            next_try = (dt.datetime.now().astimezone() + dt.timedelta(minutes=RETRY_AFTER_MIN[n - 1])).isoformat(timespec="seconds")
        store.set_state(key, "failed", reason=reason, detail=detail, next_try=next_try)
        log(f"failed {first_id}: {reason}: {detail}")
        return f"failed: {reason}" + (" (will be tried again by itself)" if next_try else "")
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ------------------------------------------------------------------ handing over, and verdicts

def decided_dir(cfg: Config) -> Path:
    return cfg.handoff / "_decided"


def hand_over(cfg: Config):
    """Session ending: a captured packet goes straight into the review queue. Agent ending: a copy
    goes into the agent's folder, and it counts as delivered only once the agent has
    acknowledged it. If the folder cannot be reached, the packet waits and is tried again."""
    for j in [j for j in store.read()["jobs"] if j["state"] == "captured" and j["packet"]]:
        path = cfg.packets / j["packet"]
        if not path.exists():
            continue
        if cfg["ending"] != "agent":
            packet.set_fields(path, {"state": "delivered"})
            store.set_state(j["key"], "delivered", problem="")
            continue
        copy = cfg.handoff / j["packet"]
        if copy.exists() or packet.read_fields(path).get("verdict", "new") != "new":
            continue
        try:
            if cfg["handoff_dir"] and not cfg.handoff.parent.exists():
                raise OSError("the folder is not there")
            text = path.read_text(encoding="utf-8").replace("\nmedia: ", f"\nmedia_folder: {packet._field(str(cfg.packets))}\nmedia: ", 1)
            store.write_text(copy, text)
            problem = ""
        except OSError as e:
            problem = "waiting: the agent's folder cannot be reached"
            log(f"handoff not possible yet: {type(e).__name__}")
        if problem != j["problem"]:
            with store.change() as d:
                job = store.find(d, j["key"])
                if job:
                    job["problem"] = problem


def read_verdicts(cfg: Config):
    """Bring acknowledgments and verdicts, written by the agent, a session or the person, into
    the packet in the captures folder (the record) and the queue."""
    changes: dict[str, dict] = {}
    for j in store.read()["jobs"]:
        if not j["packet"] or j["state"] not in ("captured", "delivered"):
            continue
        path = cfg.packets / j["packet"]
        rec = packet.read_fields(path)
        if not rec:
            continue
        state, ack, problem = j["state"], j["ack"], j["problem"]
        copy = cfg.handoff / j["packet"]
        theirs = packet.read_fields(copy) if cfg["ending"] == "agent" and copy.exists() else {}
        upd: dict = {}
        if theirs:
            ack = packet.one_line(theirs.get("ack")).lower().replace(" ", "-").replace("_", "-")
            if ack in packet.ACKS:
                if ack != rec.get("ack") or theirs.get("ack_note", "") != rec.get("ack_note", ""):
                    upd.update(ack=ack, ack_note=theirs.get("ack_note", ""))
                state = "delivered"
            else:
                ack = j["ack"]
            if packet.verdict_of(theirs) != "new" and packet.verdict_of(rec) == "new":
                problem = packet.verdict_problem(theirs)
                if not problem:
                    state = "delivered"
                    upd.update({k: theirs.get(k, "") for k in packet.VERDICT_FIELDS})
        merged = {**rec, **upd}
        v = packet.verdict_of(merged)
        if v != "new":
            problem = packet.verdict_problem(merged)
            if not problem:
                state = "delivered"
                if not merged.get("verdict_date"):
                    upd["verdict_date"] = store.now()[:10]
        elif not theirs and problem and not problem.startswith("waiting"):
            problem = ""
        done = v != "new" and not problem
        if state != rec.get("state"):
            upd["state"] = state
        if upd:
            packet.set_fields(path, upd)
            merged.update(upd)
        if done and theirs:                     # keep the agent's copy: it may hold its own notes
            dest = decided_dir(cfg) / copy.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if packet.verdict_of(theirs) == "new":
                packet.set_fields(copy, {k: merged.get(k, "") for k in packet.VERDICT_FIELDS})
            store.replace_file(copy, dest)
        new = {"state": state, "ack": ack, "problem": problem, "verdict": v if done else "new",
               **{k: packet.one_line(merged.get(k)) if done else "" for k in packet.VERDICT_FIELDS[1:]},
               "due": packet.park_is_due(merged) if done else False}
        if any(j.get(k) != x for k, x in new.items()):
            changes[j["key"]] = new
    if changes:
        with store.change() as d:
            for j in d["jobs"]:
                if j["key"] in changes:
                    if changes[j["key"]]["state"] != j["state"]:
                        j["times"][changes[j["key"]]["state"]] = store.now()
                    j.update(changes[j["key"]])


def give_verdict(cfg: Config, key: str, verdict: str, reason: str, to: str = "", until: str = "") -> dict:
    """The person's verdict, from the page or the command line. Raises ValueError in plain words."""
    j = store.find(store.read(), key)
    if not j or not j["packet"]:
        raise ValueError(f"no capture with the ID {key}")
    v = {"verdict": verdict.strip().lower(), "verdict_reason": packet.one_line(reason, 1000),
         "adopted_to": packet.one_line(to, 1000) if verdict.strip().lower() == "adopt" else "",
         "park_until": packet.one_line(until, 300) if verdict.strip().lower() == "park" else "",
         "verdict_date": store.now()[:10]}
    if v["verdict"] not in packet.VERDICTS:
        raise ValueError("the verdict must be adopt, park or drop")
    problem = packet.verdict_problem(v)
    if problem:
        raise ValueError(problem)
    path = cfg.packets / j["packet"]
    if not path.exists():
        raise ValueError(f"the packet {j['packet']} is no longer in the captures folder")
    packet.set_fields(path, v)
    read_verdicts(cfg)
    log(f"verdict {j['id']}: {v['verdict']}")
    return v


VERDICT_LINE = re.compile(r"^[\s>*`-]*([a-z]+:[\w-]+)\s*\|\s*(adopt|park|drop)\s*\|(.*)\|([^|]*?)`?\s*$", re.I)


def paste_verdicts(cfg: Config, text: str) -> list[str]:
    """Verdicts copied from a chat that cannot write files. One per line:
    ID | adopt | what it becomes and where | reason
    ID | park | what brings it back | reason
    ID | drop | - | reason"""
    out = []
    for line in text.splitlines():
        m = VERDICT_LINE.match(line)
        if not m:
            continue
        cid, v, where, reason = m.group(1), m.group(2).lower(), m.group(3).strip(), m.group(4).strip()
        try:
            give_verdict(cfg, cid, v, reason, to=where, until=where)
            out.append(f"{cid}: {v}, recorded")
        except (ValueError, OSError) as e:
            out.append(f"{cid}: not recorded, {e}")
    return out or ["No verdict lines found. Each line needs: ID | adopt, park or drop | where or until | reason"]


def waiting(d: dict) -> list[dict]:
    """The review queue: captured, no verdict yet, or parked and now due. Oldest first."""
    q = [j for j in d["jobs"] if j["state"] in ("captured", "delivered") and j["packet"]
         and (j["verdict"] == "new" or j.get("due"))]
    return sorted(q, key=lambda j: (j["times"].get("captured") or j["times"].get("delivered") or ""))


# ------------------------------------------------------------------ one pass

def run_once(cfg: Config, settle: float = 0, say=lambda s: None) -> bool:
    """One full pass. False when another run is already going (it will take the new items)."""
    lock = store.Lock("run")
    if not lock.acquire():
        return False
    try:
        make_folders(cfg)
        adopt_existing(cfg)
        with store.change() as d:
            for j in d["jobs"]:
                if j["state"] == "capturing":   # the last run was cut off in the middle of this one
                    stuck = j["attempts"] >= 3
                    j["state"] = "failed" if stuck else "ready"
                    j["reason"] = "SMS was stopped three times while capturing this" if stuck else ""
        read_verdicts(cfg)
        hand_over(cfg)
        tried: set[str] = set()
        while True:
            take_in(cfg, settle)
            now = store.now()
            job = next((j for j in store.read()["jobs"] if j["key"] not in tried and
                        (j["state"] == "ready" or (j["state"] == "failed" and j["next_try"]
                         and dt.datetime.fromisoformat(j["next_try"]) <= dt.datetime.fromisoformat(now)))), None)
            if job is None:
                break
            tried.add(job["key"])
            say(f"{job['url']}")
            say("  " + process(job, cfg))
            hand_over(cfg)
        read_verdicts(cfg)
        return True
    finally:
        lock.release()
