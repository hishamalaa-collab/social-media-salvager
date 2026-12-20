"""Video and images: download, transcript (faster-whisper), on-screen text (Tesseract, or
Apple Vision on a Mac), stills, and the links a post promises. No model judges anything here."""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

from .config import Config, app_dir, find_model, find_tool, run_tool
from .sources import PROMISE_RE, classify, find_links

OCR_MIN_CONF = 0.5
OCR_MIN_HEIGHT = 0.02   # fraction of frame height


class CaptureError(RuntimeError):
    """A failure with a plain reason the person can read. transient: worth another try by itself."""

    def __init__(self, reason: str, detail: str = "", transient: bool = False):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason, self.detail, self.transient = reason, detail, transient


# ------------------------------------------------------------------ download

class _Quiet:
    def debug(self, msg): pass
    info = warning = error = debug


def _ydl_base(cfg: Config) -> dict:
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "noprogress": True,
            "logger": _Quiet(), "socket_timeout": 30, "cachedir": str(app_dir() / "state" / "yt-dlp-cache")}
    node = find_tool("node", cfg)
    if node:                                   # YouTube needs a JavaScript runtime
        opts["js_runtimes"] = {"node": {"path": node}}
    ff = find_tool("ffmpeg", cfg)
    if ff:
        opts["ffmpeg_location"] = ff
    return opts


def _check_length(info: dict, cfg: Config):
    if info.get("is_live") or info.get("live_status") == "is_upcoming":
        raise CaptureError("this is a live stream; save it again when it has ended")
    limit = int(cfg["max_video_minutes"])
    if (info.get("duration") or 0) > limit * 60:
        raise CaptureError(f"the video is longer than your limit of {limit} minutes",
                           "change max_video_minutes in config.toml")


def fetch(url: str, work: Path, cfg: Config) -> tuple[dict, Path]:
    """(what the site says about the video, the video file)."""
    import yt_dlp
    base = _ydl_base(cfg)
    if classify(url)[0] != "tiktok":
        # Many sites keep picture and sound apart: take H.264 video (720p is plenty for
        # stills and text) plus audio, and let ffmpeg join them.
        opts = {**base, "merge_output_format": "mp4", "outtmpl": str(work / "video.%(ext)s"),
                "format": ("bv*[vcodec^=avc1][height<=720]+ba[ext=m4a]/bv*[height<=720]+ba/"
                           "b[height<=720]/bv*+ba/b")}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if info.get("_type") == "playlist" or "entries" in info:     # a post with several videos
                entries = [e for e in info.get("entries") or [] if e]
                if not entries:
                    raise CaptureError("no video found at this link")
                info = {**entries[0], "several": len(entries)}
            _check_length(info, cfg)
            several = info.pop("several", 1)
            info = ydl.process_ie_result(info, download=True)
            info["several"] = several
        files = [p for p in work.glob("video.*") if p.suffix not in (".part", ".ytdl")
                 and not re.search(r"\.f[\w-]+$", p.stem)]
        if not files:
            raise CaptureError("the video would not download")
        return info, max(files, key=lambda p: p.stat().st_size)

    # TikTok: the first pass must pick a format with both picture and sound, or yt-dlp plans a
    # merge we do not want. Each quality sits on several servers; one that fails is not fatal.
    with yt_dlp.YoutubeDL({**base, "format": "best[vcodec!=none][acodec!=none]/best"}) as ydl:
        info = ydl.extract_info(url, download=False)
    _check_length(info, cfg)
    fmts = [f for f in info.get("formats", [])
            if f.get("vcodec") not in (None, "none") and f.get("acodec") not in (None, "none")]
    fmts.sort(key=lambda f: (0 if str(f.get("vcodec", "")).startswith(("h264", "avc")) else 1,
                             -(f.get("height") or 0)))
    errors = []
    for fid in ([f["format_id"] for f in fmts] or ["best"])[:6]:
        for p in work.glob("video.*"):
            p.unlink()
        try:
            with yt_dlp.YoutubeDL({**base, "format": fid, "outtmpl": str(work / "video.%(ext)s")}) as ydl:
                ydl.process_ie_result(dict(info), download=True)
        except Exception as e:
            errors.append(f"{fid}: {str(e)[:80]}")
            continue
        files = [p for p in work.glob("video.*") if p.suffix not in (".part", ".ytdl")]
        if files:
            return info, files[0]
    raise CaptureError("the video would not download in any format", " | ".join(errors[:3]), transient=True)


# ------------------------------------------------------------------ thumbnail

THUMB_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif",
               "image/avif": ".avif"}


def save_thumbnail(url: str, work: Path) -> Path:
    """Keep the cover picture itself: platform image links expire within days."""
    import yt_dlp
    from yt_dlp.networking import Request
    from yt_dlp.networking.impersonate import ImpersonateTarget
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "logger": _Quiet(), "socket_timeout": 20}) as ydl:
        try:
            r = ydl.urlopen(Request(url, extensions={"impersonate": ImpersonateTarget("chrome")}))
        except Exception:
            r = ydl.urlopen(Request(url))           # no browser lookalike available: plain request
        kind = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        data = r.read(10_000_001)
    if kind not in THUMB_TYPES or not data or len(data) > 10_000_000:
        raise ValueError(f"not a usable picture ({kind or 'unknown type'}, {len(data)} bytes)")
    path = work / ("thumbnail" + THUMB_TYPES[kind])
    path.write_bytes(data)
    return path


# ------------------------------------------------------------------ promised links

def tiktok_links(info: dict, cfg: Config) -> tuple[list, list]:
    """The link in the creator's bio and, only if the person switched it on, links in the
    creator's own or pinned comments. Never fails the capture. No login and no cookies."""
    import yt_dlp
    from yt_dlp.networking import Request
    from yt_dlp.networking.impersonate import ImpersonateTarget
    links, notes = [], []
    page = info.get("webpage_url") or ""
    as_chrome = {"impersonate": ImpersonateTarget("chrome")}
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "logger": _Quiet(), "socket_timeout": 20}) as ydl:
        try:
            html = ydl.urlopen(Request(page, extensions=as_chrome)).read().decode("utf-8", "replace")
            m = re.search(r'<script[^>]+id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', html, re.S)
            scope = json.loads(m.group(1))["__DEFAULT_SCOPE__"] if m else {}
            item = (scope.get("webapp.video-detail") or {}).get("itemInfo", {}).get("itemStruct") or {}
            author = item.get("author") or {}
            bio = author.get("bioLink") or {}
            link = (bio.get("link") if isinstance(bio, dict) else str(bio)) or ""
            if link:
                links.append(("Bio", "", link))
            links += [("Bio", "", u) for u in find_links(author.get("signature") or "") if u != link]
            if not links:
                notes.append("No link found in the creator's bio")
        except Exception:
            notes.append("The creator's bio could not be read")
        if not cfg["sources"].get("tiktok_comments"):
            notes.append("Comments were not read (switched off)")
            return links, notes
        try:
            query = urllib.parse.urlencode({"aid": 1988, "aweme_id": str(info.get("id", "")), "count": 50, "cursor": 0})
            raw = ydl.urlopen(Request("https://www.tiktok.com/api/comment/list/?" + query,
                                      extensions=as_chrome, headers={"Referer": page})).read()
            comments = json.loads(raw).get("comments") or []
            for c in comments:
                user = c.get("user") or {}
                own = user.get("sec_uid") == info.get("channel_id") or user.get("unique_id") == info.get("uploader")
                if own or c.get("author_pin") or c.get("stick_position"):
                    links += [("Creator comment" if own else "Pinned comment", "", u)
                              for u in find_links(c.get("text"))]
            notes.append(f"{len(comments)} comments read")
        except Exception:
            notes.append("Comments could not be read")
    return links, notes


def promises_a_link(text: str) -> bool:
    return bool(PROMISE_RE.search(text or ""))


# ------------------------------------------------------------------ transcript

_whisper = None


def _ready_windows_runtime():
    """A clean Windows has no Visual C++ runtime, which the speech engine needs. If it is not
    there, load the copy that came with SMS."""
    if sys.platform != "win32":
        return
    import ctypes
    for name in ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll", "vcomp140.dll"):
        try:
            ctypes.WinDLL(name)
            continue
        except OSError:
            pass
        for folder in (Path(sys.prefix), Path(sys.prefix) / "Scripts", Path(sys.prefix) / "Lib" / "site-packages"):
            if (folder / name).exists():
                try:
                    ctypes.WinDLL(str(folder / name))
                    break
                except OSError:
                    pass


def transcribe(media: Path, cfg: Config) -> tuple[str, str, str, bool]:
    """(transcript, language, the same with [m:ss] stamps, whether the file has any sound)."""
    global _whisper
    from .packet import mmss
    audio = load_audio(media)
    if audio is None:
        return "", "", "", False
    if _whisper is None:
        model = find_model(cfg)
        if model is None:
            raise CaptureError("the speech model is missing; run the installer again")
        _ready_windows_runtime()
        from faster_whisper import WhisperModel
        threads = max(1, min(int(cfg["speech"]["threads"]), os.cpu_count() or 1))
        _whisper = WhisperModel(str(model), device="cpu", compute_type="int8", cpu_threads=threads)
    segs, info = _whisper.transcribe(audio, vad_filter=True, beam_size=5)
    segs = [(s.start, s.text.strip()) for s in segs if s.text.strip()]
    return ("\n".join(t for _, t in segs), info.language if segs else "",
            "\n".join(f"[{mmss(a)}] {t}" for a, t in segs), True)


def load_audio(media: Path):
    """The sound as 16 kHz mono float32, or None when the file has none."""
    import av
    import numpy as np
    chunks = []
    with av.open(str(media)) as c:
        if not c.streams.audio:
            return None
        rs = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in c.decode(c.streams.audio[0]):
            chunks += [f.to_ndarray().reshape(-1) for f in rs.resample(frame)]
        chunks += [f.to_ndarray().reshape(-1) for f in rs.resample(None)]
    return np.concatenate(chunks).astype(np.float32) / 32768.0 if chunks else None


def language_label(text: str, detected: str) -> str:
    ar = len(re.findall(r"[؀-ۿ]", text))
    lat = len(re.findall(r"[A-Za-z]", text))
    if ar + lat and 0.15 < ar / (ar + lat) < 0.85:
        return "mixed"
    return detected or ("ar" if ar > lat else "en" if lat else "")


# ------------------------------------------------------------------ stills

def text_frames(media: Path, outdir: Path, cfg: Config) -> list[Path]:
    """One picture per scene change, to read the on-screen text from."""
    import av
    import numpy as np
    f = cfg["frames"]
    outdir.mkdir(exist_ok=True)
    saved, last_t, last_thumb = [], -1e9, None
    with av.open(str(media)) as c:
        vs = c.streams.video[0]
        vs.thread_type = "AUTO"
        for frame in c.decode(vs):
            t = float(frame.time or 0)
            if t - last_t < f["text_every_seconds"]:
                continue
            last_t = t
            thumb = frame.to_ndarray(width=64, height=64, format="gray").astype("float32")
            if last_thumb is not None and np.abs(thumb - last_thumb).mean() < f["scene_threshold"]:
                continue
            last_thumb = thumb
            p = outdir / f"f{len(saved):03d}.png"
            _write_image(frame, p, "png", frame.width, frame.height, "rgb24")
            saved.append(p)
            if len(saved) >= f["text_max_frames"]:
                break
    return saved


def keyframes(media: Path, duration: float, outdir: Path, lang: str, cfg: Config) -> list[Path]:
    """Evenly spaced candidates (no black or blurred ones), scored by how much text is on each
    (screens beat faces); the best few are kept, in time order. Two passes, so only the chosen
    candidates are ever held in memory."""
    import av
    import numpy as np
    k = cfg["frames"]
    n, m = int(k["count"]), int(k["candidates"])
    outdir.mkdir(parents=True, exist_ok=True)
    dur = float(duration or 0)
    step = max(float(k["sample_seconds"]), dur / 240 if dur else 0)

    stats, last_t = [], -1e9                     # (t, pts, brightness, sharpness)
    with av.open(str(media)) as c:
        vs = c.streams.video[0]
        vs.thread_type = "AUTO"
        for frame in c.decode(vs):
            t = float(frame.time or 0)
            if t - last_t < step:
                continue
            last_t = t
            g = frame.to_ndarray(width=256, height=max(2, int(256 * frame.height / frame.width) // 2 * 2),
                                 format="gray").astype("float32")
            lap = (4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
            stats.append((t, frame.pts, float(g.mean()), float(lap.var())))
    if not stats:
        return []
    dur = dur or stats[-1][0] or 1.0
    lit = [s for s in stats if s[2] >= k["black_luma"]] or stats
    median = float(np.median([s[3] for s in lit]))
    good = [s for s in lit if s[3] >= k["blur_ratio"] * median] or lit
    chosen = []
    for i in range(m):
        lo, hi = dur * i / m, dur * (i + 1) / m
        seg = sorted((s for s in good if lo <= s[0] < hi), key=lambda s: abs(s[0] - (lo + hi) / 2))
        if seg:
            chosen.append(max(seg[:max(3, len(seg) // 2)], key=lambda s: s[3]))
    want = {s[1]: s for s in chosen or good[:1]}

    cands = []                                   # (t, sharpness, path)
    with av.open(str(media)) as c:
        vs = c.streams.video[0]
        vs.thread_type = "AUTO"
        for frame in c.decode(vs):
            s = want.pop(frame.pts, None)
            if s is None:
                continue
            p = outdir / f"cand_{s[0]:08.2f}.jpg"
            w, h = frame.width, frame.height
            if w > int(k["max_width"]):
                w, h = int(k["max_width"]), int(h * int(k["max_width"]) / w) // 2 * 2
            _write_image(frame, p, "mjpeg", w, h, "yuvj420p", str(int(k["jpg_quality"])))
            cands.append((s[0], s[3], p))
            if not want:
                break

    arabic = lang in ("ar", "mixed")
    scored = [(text_amount(p, arabic, cfg), sharp, t, p) for t, sharp, p in cands]
    if any(s[0] for s in scored):
        top = sorted(scored, key=lambda x: (-x[0], -x[1]))[:n]
    else:                                        # no text anywhere: even spacing
        top = [scored[i] for i in sorted({round(i * (len(scored) - 1) / max(n - 1, 1)) for i in range(n)})] if scored else []
    top.sort(key=lambda x: x[2])
    out = []
    for i, (_amount, _sharp, t, p) in enumerate(top, 1):
        q = outdir / f"frame-{i}_{int(t // 60)}m{t % 60:04.1f}s.jpg"
        p.replace(q)
        out.append(q)
    for p in outdir.glob("cand_*.jpg"):
        p.unlink()
    return out


def _write_image(frame, path: Path, codec: str, w: int, h: int, pix: str, quality: str = ""):
    import av
    with av.open(str(path), "w", format="image2", options={"update": "1"}) as out:
        s = out.add_stream(codec, options={"qmin": quality, "qmax": quality} if quality else {})
        s.width, s.height, s.pix_fmt = w, h, pix
        for pkt in s.encode(frame.reformat(width=w, height=h, format=pix)):
            out.mux(pkt)
        for pkt in s.encode():
            out.mux(pkt)


# ------------------------------------------------------------------ text in pictures

def can_read_text(cfg: Config) -> bool:
    return sys.platform == "darwin" or bool(find_tool("tesseract", cfg))


def _tesseract(path: Path, arabic: bool, cfg: Config) -> str:
    exe = find_tool("tesseract", cfg)
    if not exe:
        return ""
    cmd = [exe, path, "-", "-l", "ara+eng" if arabic else "eng"]
    own = app_dir() / "tools" / "tessdata"       # our language files; an existing Tesseract may lack Arabic
    if (own / "ara.traineddata").exists() and (own / "eng.traineddata").exists():
        cmd += ["--tessdata-dir", own]
    r = run_tool(cmd, text=True, encoding="utf-8", errors="replace", timeout=180,
                 env={**os.environ, "OMP_THREAD_LIMIT": "2"})
    if r.returncode != 0:
        raise CaptureError("the text reader failed", (r.stderr or "").strip()[:200])
    return r.stdout


def _vision(path: Path, arabic: bool, fast: bool) -> list[tuple[str, float, float]]:
    """(text, confidence, height) per line, from Apple Vision."""
    import Quartz
    import Vision
    from Foundation import NSURL
    src = Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(str(path)), None)
    if src is None:
        return []
    img = Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelFast if fast
                             else Vision.VNRequestTextRecognitionLevelAccurate)
    req.setUsesLanguageCorrection_(not fast)
    try:
        req.setRecognitionLanguages_(["ar-SA", "en-US"] if arabic else ["en-US"])
    except Exception:
        pass
    ok, _ = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(img, None).performRequests_error_([req], None)
    out = []
    for obs in (req.results() or []) if ok else []:
        cand = obs.topCandidates_(1)
        if cand:
            out.append((cand[0].string(), cand[0].confidence(), obs.boundingBox().size.height))
    return out


def text_amount(path: Path, arabic: bool, cfg: Config) -> int:
    """How many characters of text are on one picture; only used to rank stills."""
    try:
        if sys.platform == "darwin":
            text = "".join(t for t, conf, _ in _vision(path, arabic, fast=True) if conf >= 0.3)
        else:
            text = _tesseract(path, arabic, cfg)
    except Exception:
        return 0
    return len(re.sub(r"\s+", "", text))


def read_text(images: list[Path], lang: str, cfg: Config) -> list[str]:
    """The lines of text on the pictures, each line once."""
    arabic = lang in ("ar", "mixed")
    seen, out = set(), []
    for p in images:
        if sys.platform == "darwin":
            lines = [t for t, conf, h in _vision(p, arabic, fast=False) if conf >= OCR_MIN_CONF and h >= OCR_MIN_HEIGHT]
        else:
            lines = _tesseract(p, arabic, cfg).splitlines()
        for line in lines:
            line = line.strip()
            key = re.sub(r"\W+", "", line.lower())
            # Greek and Cyrillic look-alikes are reading noise
            if len(key) < 3 or key in seen or re.search(r"[\u0370-\u03FF\u0400-\u04FF]", line):
                continue
            seen.add(key)
            out.append(line)
    return out
