"""Where things live, the person's settings, and how SMS finds the tools it uses."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"


def app_dir() -> Path:
    """Settings, tools, the speech model and the queue. Never in the captures folder."""
    if os.environ.get("SMS_HOME"):
        return Path(os.environ["SMS_HOME"])
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "SocialMediaSalvager"
    if MAC:
        return Path.home() / "Library" / "Application Support" / "SocialMediaSalvager"
    return Path.home() / ".local" / "share" / "social-media-salvager"


USES = ("read", "ai", "agent")

DEFAULTS: dict = {
    "captures_dir": str(Path.home() / "Social Media Salvager"),
    "use": "ai",                    # read | ai | agent: only what the page shows first
    "ending": "session",            # session | agent (an older hand-off; no question asks for it)
    "handoff_dir": "",              # agent ending only; empty = <captures_dir>/handoff
    "media": "frames",              # none | frames | all
    "phone_app": "",                # "" (none: links are pasted on the computer) | ticktick
    "start_at_signin": False,
    "port": 8377,
    "check_every_seconds": 120,
    "max_video_minutes": 180,
    "sources": {"tiktok_comments": False},
    "speech": {"model": "small", "model_dir": "", "threads": 4},
    "frames": {"count": 4, "candidates": 12, "max_width": 1080, "jpg_quality": 3,
               "sample_seconds": 0.5, "black_luma": 24, "blur_ratio": 0.35,
               "text_every_seconds": 2.0, "text_max_frames": 30, "scene_threshold": 12.0},
    "tools": {"ffmpeg": "", "tesseract": "", "node": "", "defuddle": "", "chrome": ""},
}


class Config:
    def __init__(self, data: dict):
        self.data = data

    def __getitem__(self, key):
        return self.data[key]

    @property
    def use(self) -> str:
        return self["use"] if self["use"] in USES else "ai"

    @property
    def captures_root(self) -> Path:
        return Path(self["captures_dir"]).expanduser()

    @property
    def packets(self) -> Path:
        return self.captures_root / "captures"

    @property
    def media(self) -> Path:
        return self.packets / "_media"

    @property
    def drop(self) -> Path:
        return self.captures_root / "drop"

    @property
    def handoff(self) -> Path:
        h = self["handoff_dir"]
        return Path(h).expanduser() if h else self.captures_root / "handoff"


def config_path() -> Path:
    return app_dir() / "config.toml"


def is_set_up() -> bool:
    return config_path().exists()


def load() -> Config:
    data = json.loads(json.dumps(DEFAULTS))
    p = config_path()
    if p.exists():
        for k, v in tomllib.loads(p.read_text(encoding="utf-8-sig")).items():
            if isinstance(v, dict) and isinstance(data.get(k), dict):
                data[k].update(v)
            else:
                data[k] = v
    return Config(data)


def _toml(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(str(v), ensure_ascii=False)


COMMENTS = {
    "captures_dir": "Where your captures and the drop folder for screenshots live.",
    "use": 'What your page shows first: "read", "ai" or "agent". All three always work.',
    "media": '"none", "frames" (a few stills) or "all" (the video file too).',
    "phone_app": '"ticktick", or "" for no phone route. Change it with: social-media-salvager --ticktick',
    "start_at_signin": "Change this with: social-media-salvager --setup",
    "tiktok_comments": "Off by default. See the README before you turn it on.",
    "model": '"small", or "medium": better with Arabic dialect, 1.5 GB more. Change it with: social-media-salvager --speech-model medium',
    "model_dir": "A folder that holds model.bin, to use instead. Empty = the model named above.",
}


ONLY_IF_SET = ("ending", "handoff_dir")


def save(cfg: Config) -> Path:
    p = config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    lines, tables = ["# Social Media Salvager settings", ""], []
    for k, v in cfg.data.items():
        if k in ONLY_IF_SET and v == DEFAULTS[k]:
            continue
        if isinstance(v, dict):
            tables.append((k, v))
            continue
        if k in COMMENTS:
            lines.append("# " + COMMENTS[k])
        lines.append(f"{k} = {_toml(v)}")
    for name, table in tables:
        lines += ["", f"[{name}]"]
        for k, v in table.items():
            if k in COMMENTS:
                lines.append("# " + COMMENTS[k])
            lines.append(f"{k} = {_toml(v)}")
    tmp = p.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return p


# ------------------------------------------------------------------ finding tools

def _first(*candidates) -> str | None:
    for c in candidates:
        if c and Path(c).is_file():
            return str(c)
    return None


def find_tool(name: str, cfg: Config | None = None) -> str | None:
    """The person's own setting first, then what the installer fetched, then what is on the machine."""
    cfg = cfg or load()
    own = cfg["tools"].get(name)
    tools = app_dir() / "tools"
    exe = ".exe" if WINDOWS else ""
    if name == "ffmpeg":
        hit = _first(own, shutil.which("ffmpeg"))
        if hit:
            return hit
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return None
    if name == "tesseract":
        return _first(own, tools / "tesseract" / f"tesseract{exe}", shutil.which("tesseract"),
                      r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                      Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
                      "/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract")
    if name == "node":
        return _first(own, tools / "node" / ("node.exe" if WINDOWS else "bin/node"), shutil.which("node"),
                      r"C:\Program Files\nodejs\node.exe", "/opt/homebrew/bin/node", "/usr/local/bin/node")
    if name == "defuddle":
        shim = shutil.which("defuddle")
        beside = Path(shim).parent / "node_modules" / "defuddle" / "dist" / "cli.js" if shim else None
        return _first(own, tools / "defuddle" / "node_modules" / "defuddle" / "dist" / "cli.js", beside)
    if name == "chrome":
        local = os.environ.get("LOCALAPPDATA", "")
        return _first(own, shutil.which("chrome"), shutil.which("msedge"), shutil.which("google-chrome"),
                      r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                      r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                      os.path.join(local, r"Google\Chrome\Application\chrome.exe") if local else None,
                      r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                      r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                      "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")
    raise KeyError(name)


MODEL_FILES = ("config.json", "model.bin", "tokenizer.json")


def is_model(folder: Path) -> bool:
    return all((folder / f).is_file() for f in MODEL_FILES)


def find_model(cfg: Config | None = None) -> Path | None:
    """A faster-whisper `small` model: the setting, the installer's, or one already cached."""
    cfg = cfg or load()
    own = cfg["speech"].get("model_dir")
    if own and is_model(Path(own).expanduser()):
        return Path(own).expanduser()
    size = cfg["speech"].get("model") or "small"
    if is_model(app_dir() / "models" / size):
        return app_dir() / "models" / size
    hub = Path(os.environ.get("HF_HUB_CACHE") or
               Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub")
    for snap in sorted((hub / f"models--Systran--faster-whisper-{size}" / "snapshots").glob("*")):
        if is_model(snap):
            return snap
    return None


def copy_text(text: str) -> bool:
    """Put text on the clipboard. False when that did not work."""
    cmd = [os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "clip.exe")] if WINDOWS else ["pbcopy"]
    try:
        return subprocess.run(cmd, input=text.encode("ascii"), capture_output=True, timeout=10).returncode == 0
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def run_tool(cmd: list, **kw) -> subprocess.CompletedProcess:
    """Run a helper program quietly: no console window flashing up from the background watcher."""
    if WINDOWS:
        kw.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
    kw.setdefault("stdin", subprocess.DEVNULL)
    kw.setdefault("capture_output", True)
    return subprocess.run([str(c) for c in cmd], **kw)
