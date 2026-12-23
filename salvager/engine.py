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

from . import config, connectors, history, media, packet, pages, readable, sources, store
from .config import Config
from .media import CaptureError
from .packet import Capture

IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp")
UNREADABLE_IMAGES = (".heic", ".heif", ".gif")
RETRY_AFTER_MIN = (10, 60, 360)         # a network failure is tried again by itself, three times
DEPTHS = ("brief", "standard", "full")   # how much to capture; standard unless the note says otherwise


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


# ------------------------------------------------------------------ taking things in

def parse_depth(note: str, tags=()) -> tuple[str, str]:
    """Capture depth from a tag (brief, full, standard), a #brief or #full anywhere in the note, or
    brief or full as the note's first word. Returns (depth, the note without the depth word)."""
    for t in tags or ():
        t = str(t).strip().lower().lstrip("#")
        if t in DEPTHS:
            return t, note
    note = note or ""
    m = re.search(r"(?<![\w/])#(brief|full|standard)\b", note, re.I)
    if m:
        return m.group(1).lower(), re.sub(r"\s*(?<![\w/])#" + m.group(1) + r"\b", "", note, count=1).strip()
    m = re.match(r"\s*(brief|full)\b(?:[\s:.,;-]+|$)", note, re.I)
    if m:
        return m.group(1).lower(), note[m.end():].strip()
    return "standard", note.strip()


def add_link(d: dict, url: str, note: str, via: str, tags=(), ref: dict | None = None) -> tuple[dict, bool]:
    """Put a link in the queue. (job, True) when it is new, (the earlier job, False) when not.
    tags: the to-do app's tags, for the depth. ref: where it came from, to mark it done later."""
    depth, note = parse_depth(note, tags)
    cid = sources.capture_id(url)
    cid = d["aliases"].get(cid, cid)
    for j in d["jobs"]:
        if j["id"] == cid:
            if ref and ref != j.get("ref"):     # the same post sent again: tick the new task too
                if j["state"] == "failed" and j.get("ref"):
                    d.setdefault("done_refs", []).append(j["ref"])
                elif j["state"] != "failed":
                    d.setdefault("done_refs", []).append(ref)
            if j["state"] == "failed":          # sharing it again is a wish to try again
                j.update(state="ready", attempts=0, next_try="", reason="", detail="", note=note or j["note"],
                         depth=depth)
                if ref:
                    j["ref"] = ref
                j["times"]["ready"] = store.now()
                return j, True
            return j, False
    url = sources.clean_url(url)
    src, kind = sources.classify(url)
    job = store.new_job(url, packet.one_line(note, 1000), via, id=cid, source=src, kind=kind, depth=depth,
                        ref=ref or {})
    d["jobs"].append(job)
    return job, True


def add(url: str, note: str = "", via: str = "the command line") -> tuple[dict, bool]:
    with store.change() as d:
        return add_link(d, url, note, via)


def take_from_app(cfg: Config) -> list[tuple[str, str, str, list, str]]:
    """Open tasks in the person's to-do app: (mark, url, note, tags, task ref). A task without a
    link is left alone. If the app cannot be reached, nothing is lost: it is read next time."""
    app = connectors.get(cfg["phone_app"]) if cfg["phone_app"] else None
    if not app or not app.is_set_up():
        return []
    try:
        tasks = app.open_tasks()
        problem = ""
    except connectors.SignInNeeded as e:
        tasks, problem = [], str(e)
    except Exception as e:
        tasks, problem = [], f"{app.name} could not be reached just now; it is tried again on the next check"
        log(f"phone app: {type(e).__name__}: {packet.one_line(str(e), 200)}")
    if problem != store.read().get("app_problem", ""):
        with store.change() as d:
            d["app_problem"] = problem
        if problem:
            log(f"phone app: {problem}")
    out = []
    for t in tasks:
        url = sources.first_url(t.note) or sources.first_url(t.title)
        if not url:
            continue
        note = packet.one_line(t.note.replace(url, " "))
        out.append((f"{app.key}:{t.ref}", url, note, t.tags, t.ref))
    return out


def settle_tasks(cfg: Config):
    """Tick the to-do app's task for each capture that is safely in the folder, so it stays in
    the app as the person's history. A failed capture keeps its task open, to be seen."""
    d = store.read()
    todo = [(None, r) for r in d.get("done_refs", [])]
    todo += [(j["key"], j["ref"]) for j in d["jobs"]
             if j.get("ref") and not j["ref"].get("done") and j["state"] in ("captured", "delivered")]
    if not todo:
        return
    done_keys, done_extra = [], []
    for key, ref in todo:
        app = connectors.get(ref.get("app", ""))
        if not app or not app.is_set_up():
            continue
        try:
            app.mark_done(ref["task"])
        except connectors.SignInNeeded as e:
            log(f"phone app: {e}")
            break
        except Exception as e:
            log(f"phone app: could not tick a task yet: {type(e).__name__}")
            break
        (done_keys.append(key) if key else done_extra.append(ref))
    if done_keys or done_extra:
        with store.change() as d:
            d["done_refs"] = [r for r in d.get("done_refs", []) if r not in done_extra]
            for j in d["jobs"]:
                if j["key"] in done_keys:
                    j["ref"]["done"] = True


def take_in(cfg: Config, settle: float = 0):
    """New tasks in the person's to-do app and new images in the drop folder. settle: leave an
    image alone until it has been quiet for a few seconds, so one still being saved is not read
    half-way. There is no file for the phone to write: links come from the to-do app or the page."""
    tasks = take_from_app(cfg)
    images = []
    if cfg.drop.is_dir():
        for p in sorted(cfg.drop.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_TYPES + UNREADABLE_IMAGES \
                    and p.stat().st_mtime <= time.time() - min(settle, 5) and p.stat().st_size:
                images.append((p, hashlib.sha256(p.read_bytes()).hexdigest()[:16]))
    known = store.read()
    seen = set(known["seen_lines"])
    fresh = []                                  # (mark, url, note, via, tags, ref)
    for mark, url, note, tags, ref in tasks:
        if mark not in seen:
            seen.add(mark)
            fresh.append((mark, url, note, connectors.CONNECTORS.get(cfg["phone_app"], "a to-do app"), tags,
                          {"app": cfg["phone_app"], "task": ref}))
    ids = {j["id"] for j in known["jobs"]}
    new_images = [(p, h) for p, h in images if f"image:{h}" not in ids]
    if not fresh and not new_images:
        return
    with store.change() as d:
        for mark, url, note, via, tags, ref in fresh:
            if mark not in d["seen_lines"]:
                d["seen_lines"].append(mark)
                add_link(d, url, note, via, tags, ref)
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


def for_depth(cfg: Config, depth: str) -> Config:
    """The settings for one capture at this depth. Full keeps three times the stills and reads
    twice the frames for text on screen."""
    if depth != "full":
        return cfg
    data = {**cfg.data, "frames": dict(cfg["frames"])}
    f = data["frames"]
    f["count"], f["candidates"] = max(int(f["count"]), 12), max(int(f["candidates"]), 36)
    f["text_max_frames"] = int(f["text_max_frames"]) * 2
    return Config(data)


def capture_video(url: str, src: str, work: Path, cfg: Config, check, depth: str = "standard") -> Capture:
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
    brief = depth == "brief"
    if brief:
        c.got.append("brief: no stills and no text on screen, as asked")
    elif not media.can_read_text(cfg):
        c.missing.append("on-screen text (Tesseract was not found)")
    else:
        shown = _step(c, "on-screen text",
                      lambda: media.read_text(media.text_frames(file, work / "text", cfg), c.language, cfg))
        if shown is not None:
            c.onscreen = shown
            c.got.append("on-screen text" if shown else "stills checked, no text on screen")
    if cfg["media"] != "none" and not brief:
        c.files = _step(c, "stills", lambda: media.keyframes(file, c.duration_s, work / "stills", c.language, cfg)) or []
        if c.files:
            c.got.append(f"{len(c.files)} stills")
    if cfg["media"] == "all":
        c.files = (c.files or []) + [file]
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
    url, depth = job["url"], job.get("depth") or "standard"
    if not sources.platform_id(url):            # short and share links: find out where they lead
        url = sources.resolve_url(url)
    src, kind = sources.classify(url)
    if sources.platform_id(url):
        check(sources.platform_id(url))
    if kind == "video" and not (src == "tiktok" and "/photo/" in url):
        try:
            return capture_video(url, src, work, for_depth(cfg, depth), check, depth)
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
        store.write_text(path, packet.render(c, job["note"], job["via"], kept, captured,
                                            job.get("depth") or "standard"))
        try:
            readable.write(cfg, path.name)
        except OSError as e:
            log(f"readable page not written: {type(e).__name__}")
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
            if job.get("ref"):                  # the task for a post already captured: tick it
                d.setdefault("done_refs", []).append(job["ref"])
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
               "adopt_as": packet.adopt_as_of(merged) if done else "",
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
    _history(cfg)


def _history(cfg: Config):
    """Keep history.html, and a readable page for every capture, in step. A folder that cannot be
    written to is no reason to stop."""
    try:
        d = store.read()
        readable.write_missing(cfg, [j["packet"] for j in d["jobs"] if j.get("packet")])
        history.write(cfg, d)
    except OSError as e:
        log(f"history.html not written: {type(e).__name__}")


def give_verdict(cfg: Config, key: str, verdict: str, reason: str = "", to: str = "", until: str = "",
                 adopt_as: str = "") -> dict:
    """A decision, from the page, the command line or pasted lines. Every line beside the decision is
    optional. verdict: adopt, park or drop, or one of the five boxes (fix, reference, ...).
    Raises ValueError in plain words."""
    j = store.find(store.read(), key)
    if not j or not j["packet"]:
        raise ValueError(f"no capture with the ID {key}")
    c = packet.choice(verdict)
    if not c:
        raise ValueError("the decision must be adopt, adopt with fix, adopt as reference, park or drop")
    v, kind = c
    if v == "adopt" and adopt_as:
        kind = packet.one_line(adopt_as).lower()
    rec = {"verdict": v, "adopt_as": kind if v == "adopt" else "",
           "verdict_reason": packet.one_line(reason, 1000),
           "adopted_to": packet.one_line(to, 1000) if v == "adopt" else "",
           "park_until": packet.one_line(until, 300) if v == "park" else "",
           "verdict_date": store.now()[:10]}
    problem = packet.verdict_problem(rec)
    if problem:
        raise ValueError(problem)
    path = cfg.packets / j["packet"]
    if not path.exists():
        raise ValueError(f"the capture {j['packet']} is no longer in the captures folder")
    packet.set_fields(path, rec)
    read_verdicts(cfg)
    log(f"verdict {j['id']}: {v}{' ' + kind if kind else ''}")
    return rec


# The one optional line after a tap on the page, and the field it fills.
LINE_FOR = {"use": "", "fix": "verdict_reason", "reference": "adopted_to", "park": "park_until", "drop": "verdict_reason"}


def decide(cfg: Config, key: str, box: str, line: str = "") -> dict:
    """One tap on one of the five boxes, and later perhaps its optional line. Tapping the box the
    capture already has keeps what a session wrote (the file it made, a date) and only adds the line."""
    c = packet.choice(box)
    if not c:
        raise ValueError("choose adopt, adopt with fix, adopt as reference, park or drop")
    v, kind = c
    j = store.find(store.read(), key)
    if not j or not j["packet"]:
        raise ValueError(f"no capture with the ID {key}")
    rec = packet.read_fields(cfg.packets / j["packet"])
    same = packet.verdict_of(rec) == v and (v != "adopt" or packet.adopt_as_of(rec) == kind)
    keep = {k: packet.one_line(rec.get(k)) for k in ("verdict_reason", "adopted_to", "park_until")} if same else \
        {"verdict_reason": "", "adopted_to": "", "park_until": ""}
    target = LINE_FOR[kind or v]
    if target and packet.one_line(line):
        keep[target] = line
    return give_verdict(cfg, key, v, keep["verdict_reason"], keep["adopted_to"], keep["park_until"], kind)


VERDICT_LINE = re.compile(r"^[\s>*`-]*([a-z]+:[\w-]+)\s*\|\s*(adopt\s+with\s+(?:a\s+)?fix|adopt\s+as\s+(?:a\s+)?reference|"
                          r"adopt|park|drop|fix|reference)\s*\|(.*)\|([^|]*?)`?\s*$", re.I)


def paste_verdicts(cfg: Config, text: str) -> list[str]:
    """Decisions copied from a chat that cannot write files. One per line:
    ID | adopt | the name of what was made | why
    ID | adopt with fix | the name of what was made | what changed
    ID | adopt as reference | which project or purpose | why
    ID | park | what brings it back | why
    ID | drop | - | why"""
    out = []
    for line in text.splitlines():
        m = VERDICT_LINE.match(line)
        if not m:
            continue
        cid, word, where, reason = m.group(1), m.group(2), m.group(3).strip(), m.group(4).strip()
        where = "" if where in ("-", "\u2013") else where
        v, kind = packet.choice(word)
        try:
            give_verdict(cfg, cid, v, reason, to=where, until=where, adopt_as=kind)
            out.append(f"{cid}: {packet.DECISION_WORDS[(v, kind)].lower()}, recorded")
        except (ValueError, OSError) as e:
            out.append(f"{cid}: not recorded, {e}")
    return out or ["No decision lines found. Each line needs: ID | adopt, adopt with fix, adopt as reference, "
                   "park or drop | what was made, the purpose or what brings it back | why"]


def waiting(d: dict) -> list[dict]:
    """The review queue: captured, no verdict yet, or parked and now due. Oldest first."""
    q = [j for j in d["jobs"] if j["state"] in ("captured", "delivered") and j["packet"]
         and (j["verdict"] == "new" or j.get("due"))]
    return sorted(q, key=lambda j: (j["times"].get("captured") or j["times"].get("delivered") or ""))


# ------------------------------------------------------------------ one pass

def summary(results: list[str], d: dict | None = None) -> list[str]:
    """TT's closing line for a run, then how many wait to be decided. results: what process() said."""
    filed = sum(r.startswith("captured") for r in results)
    again = sum(r == "already captured" for r in results)
    fails = [r[len("failed: "):] for r in results if r.startswith("failed")]
    line = f"{len(results)} in, {filed} filed, {len(fails)} failed"
    if fails:
        line += " (" + "; ".join(fails) + ")"
    if again:
        line += f", {again} already here"
    return [line, waiting_line(d if d is not None else store.read())]


def tally(d: dict) -> dict:
    """The four counts a person reads: waiting to be decided, in progress, failed, decided."""
    n, filed = len(waiting(d)), sum(j["state"] in ("captured", "delivered") for j in d["jobs"])
    return {"waiting": n, "active": sum(j["state"] in ("ready", "capturing") for j in d["jobs"]),
            "failed": sum(j["state"] == "failed" for j in d["jobs"]), "decided": filed - n}


def waiting_line(d: dict) -> str:
    return f"{len(waiting(d))} waiting to be decided"


def run_once(cfg: Config, settle: float = 0, say=lambda s: None, results: list | None = None) -> bool:
    """One full pass. False when another run is already going (it will take the new items).
    results: if given, gets one line per capture tried, for summary()."""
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
            said = process(job, cfg)
            if results is not None:
                results.append(said)
            say("  " + said)
            hand_over(cfg)
            settle_tasks(cfg)
            _history(cfg)
        settle_tasks(cfg)
        read_verdicts(cfg)
        return True
    finally:
        lock.release()
