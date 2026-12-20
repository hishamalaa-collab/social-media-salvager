"""Setup, the background service, updates, the problem report and uninstall."""
from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import time
from importlib import metadata, resources
from pathlib import Path

from . import COMMAND, VERSION, config, engine, server, store
from .config import MAC, WINDOWS, app_dir

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "SocialMediaSalvager"
AGENT_LABEL = "com.socialmediasalvager.watcher"


def ask(question: str, options: list[tuple[str, str]], default: str) -> str:
    print(f"\n{question}")
    for i, (_, text) in enumerate(options, 1):
        print(f"  {i}. {text}")
    pick = next(i for i, (k, _) in enumerate(options, 1) if k == default)
    while True:
        a = input(f"Number [{pick}]: ").strip() or str(pick)
        if a.isdigit() and 1 <= int(a) <= len(options):
            return options[int(a) - 1][0]
        print("  Please type one of the numbers.")


def yes(question: str, default: bool) -> bool:
    while True:
        a = input(f"\n{question} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
        if not a:
            return default
        if a in ("y", "yes", "n", "no"):
            return a[0] == "y"


def ask_folder(question: str, default: str) -> str:
    while True:
        a = input(f"\n{question}\n  [{default}]: ").strip().strip('"') or default
        p = Path(a).expanduser()
        if not p.is_absolute():
            print("  Please give the full path.")
            continue
        try:
            p.mkdir(parents=True, exist_ok=True)
            return str(p)
        except OSError as e:
            print(f"  That folder cannot be used ({e.strerror}).")


# ------------------------------------------------------------------ setup

def instruction(name: str, cfg: config.Config) -> str:
    text = resources.files("salvager").joinpath("instructions", name).read_text(encoding="utf-8")
    return (text.replace("{{CAPTURES}}", str(cfg.packets)).replace("{{HANDOFF}}", str(cfg.handoff))
            .replace("{{COMMAND}}", COMMAND))


def write_instructions(cfg: config.Config) -> list[str]:
    """Put the instruction for the chosen ending beside the captures, with the real paths in it."""
    root, made = cfg.captures_root, []
    name = "AGENT-INSTRUCTION.md" if cfg["ending"] == "agent" else "SESSION-INSTRUCTION.md"
    store.write_text(root / name, instruction(name, cfg))
    made.append(name)
    if cfg["ending"] == "session":              # coding tools read these by themselves
        for pointer in ("CLAUDE.md", "AGENTS.md"):
            if not (root / pointer).exists():
                store.write_text(root / pointer, POINTER)
                made.append(pointer)
    return made


POINTER = ("This folder holds saved posts from Social Media Salvager that wait for a decision.\n"
           "Read SESSION-INSTRUCTION.md in this folder and follow it.\n")


def setup(defaults: bool = False):
    cfg = config.load()
    d = cfg.data
    first = not config.is_set_up()
    if not defaults:
        print("\nSetting up Social Media Salvager. Press Enter to take the answer in brackets.")
        d["captures_dir"] = ask_folder(
            "Where should your captures land? For sharing from your phone, pick a folder that syncs\n"
            "(iCloud Drive, Google Drive, OneDrive, Dropbox).", d["captures_dir"])
        d["ending"] = ask("Who goes through the captures with you?", [
            ("session", "A chat or coding session I open when I want (Claude, ChatGPT, Claude Code, Codex, Antigravity)"),
            ("agent", "My own always-on agent, which watches a folder")], d["ending"])
        if d["ending"] == "agent":
            h = ask_folder("Which folder does your agent watch?", str(cfg.handoff))
            d["handoff_dir"] = "" if Path(h) == cfg.captures_root / "handoff" else h
        d["media"] = ask("What should be kept beside the text?", [
            ("frames", "A few stills from each video (recommended)"),
            ("all", "The stills and the whole video file (takes much more space)"),
            ("none", "Text only")], d["media"])
        d["start_at_signin"] = yes("Start checking your inbox by itself each time you sign in to this computer?",
                                   d["start_at_signin"] or first)
    Path(d["captures_dir"]).expanduser().mkdir(parents=True, exist_ok=True)
    config.save(cfg)
    engine.make_folders(cfg)
    if cfg["ending"] == "agent":
        cfg.handoff.mkdir(parents=True, exist_ok=True)
    made = write_instructions(cfg)
    set_signin(bool(d["start_at_signin"]))
    print(f"\nReady. Your captures live in {cfg.captures_root}")
    print(f"  Your instruction: {cfg.captures_root / made[0]}")
    print(f"  Save a link:      {COMMAND} \"https://...\" \"why I saved this\"")
    print(f"  Open the page:    {COMMAND}")


def background_cmd() -> list[str]:
    exe = Path(sys.executable)
    quiet = exe.with_name("pythonw.exe")
    return [str(quiet if WINDOWS and quiet.exists() else exe), "-m", "salvager", "--service"]


def set_signin(on: bool):
    if WINDOWS:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(background_cmd()))
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
    elif MAC:
        import plistlib
        p = Path.home() / "Library" / "LaunchAgents" / f"{AGENT_LABEL}.plist"
        if on:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(plistlib.dumps({"Label": AGENT_LABEL, "ProgramArguments": background_cmd(),
                                          "RunAtLoad": True, "ProcessType": "Background"}))
        else:
            p.unlink(missing_ok=True)


# ------------------------------------------------------------------ the background service

def start() -> bool:
    if server.running():
        return True
    kw: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
                "cwd": str(app_dir())}
    app_dir().mkdir(parents=True, exist_ok=True)
    if WINDOWS:
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    subprocess.Popen(background_cmd(), **kw)
    for _ in range(60):
        time.sleep(0.25)
        if server.running():
            return True
    return False


def stop() -> bool:
    """True when it was running and has stopped. A capture in progress starts again next time."""
    if not server.running():
        return False
    server.tell("/api/stop")
    for _ in range(40):
        time.sleep(0.25)
        if not server.running():
            return True
    return False


def open_page():
    import webbrowser
    url = f"http://{server.HOST}:{config.load()['port']}/"
    if not start():
        sys.exit(f"The page did not start. Another program may be using port {config.load()['port']}: "
                 f"change port in {config.config_path()}, or run {COMMAND} --diagnose")
    print(f"Your page: {url}\nIt keeps checking your inbox after you close it. To stop it: {COMMAND} --stop")
    webbrowser.open(url)


# ------------------------------------------------------------------ update, diagnose

def update():
    """A new yt-dlp: the part that platforms break most often."""
    uv = app_dir() / "tools" / ("uv.exe" if WINDOWS else "uv")
    cmd = ([str(uv), "pip", "install", "--python", sys.executable] if uv.exists()
           else [sys.executable, "-m", "pip", "install"])
    before = _version("yt-dlp")
    was_running = stop()
    print("Getting the newest yt-dlp ...")
    r = subprocess.run(cmd + ["--upgrade", "yt-dlp", "yt-dlp-ejs"])
    if was_running:
        start()
    if r.returncode:
        sys.exit("The update did not work. Check your connection and try again.")
    after = subprocess.run([sys.executable, "-c", "from importlib.metadata import version as v; print(v('yt-dlp'))"],
                           capture_output=True, text=True).stdout.strip()
    print(f"yt-dlp {after}" + (" (was already the newest)" if after == before else f" (was {before})"))


def _version(pkg: str) -> str:
    try:
        return metadata.version(pkg)
    except metadata.PackageNotFoundError:
        return "missing"


def scrub(line: str) -> str:
    """Take links, file names, accounts and the person's own folder names out of a log line."""
    line = re.sub(r"https?://\S+", "<link>", line)
    line = re.sub(r"\b(tiktok|youtube|instagram|facebook|x|linkedin|web|image|file):[^\s;]+", r"\1:<id>", line)
    line = re.sub(r"\[(\w+)\] [\w-]+:", r"[\1] <id>:", line)
    line = re.sub(r"[A-Za-z]:[\\/][^\"'<>|]*|(?<!\w)/(?:Users|home|Volumes|private|var)/[^\"'<>|]*", "<path>", line)
    line = re.sub(r"['\"][^'\"]{3,}['\"]", "<text>", line)
    return re.sub(r"@[\w.]+", "@<account>", line)


def diagnose() -> Path:
    cfg = config.load()
    d = store.read()

    def tool_version(name: str, *args: str) -> str:
        exe = config.find_tool(name, cfg)
        if not exe:
            return "not found"
        try:
            r = config.run_tool([exe, *args], text=True, encoding="utf-8", errors="replace", timeout=20)
            return ((r.stdout or r.stderr).strip().splitlines() or ["found"])[0][:80]
        except Exception as e:
            return f"found, but did not run ({type(e).__name__})"

    logf = store.state_dir() / "log.txt"
    lines = logf.read_text(encoding="utf-8", errors="replace").splitlines() if logf.exists() else []
    errors = [x for x in lines if re.search(r"failed|partial|error|watcher:|not possible", x)][-15:]
    out = [f"Social Media Salvager {VERSION}: problem report",
           "No links, titles, notes, names or folders are in this report.", "",
           f"System: {platform.system()} {platform.release()} {platform.version()} {platform.machine()}",
           f"Python: {platform.python_version()}",
           *(f"{p}: {_version(p)}" for p in ("yt-dlp", "yt-dlp-ejs", "faster-whisper", "ctranslate2", "onnxruntime",
                                             "av", "curl-cffi")),
           f"ffmpeg: {tool_version('ffmpeg', '-version')}", f"tesseract: {tool_version('tesseract', '--version')}",
           f"node: {tool_version('node', '--version')}",
           f"defuddle: {'found' if config.find_tool('defuddle', cfg) else 'not found'}",
           f"browser: {'found' if config.find_tool('chrome', cfg) else 'not found'}",
           f"speech model: {'found' if config.find_model(cfg) else 'not found'}", "",
           f"Ending: {cfg['ending']} · media: {cfg['media']} · starts at sign-in: {cfg['start_at_signin']} · "
           f"TikTok comments: {cfg['sources'].get('tiktok_comments')}",
           f"Service running: {server.running()}",
           "Captures: " + ", ".join(f"{s} {sum(j['state'] == s for j in d['jobs'])}" for s in store.STATES), "",
           "Last errors:", *([scrub(x) for x in errors] or ["none"])]
    p = store.state_dir() / "problem-report.txt"
    store.write_text(p, "\n".join(out) + "\n")
    print("\n".join(out) + f"\n\nSaved as {p}")
    return p


# ------------------------------------------------------------------ uninstall

MADE_BY_SMS = ("inbox.md", "captures", "drop", "handoff", "AGENT-INSTRUCTION.md", "SESSION-INSTRUCTION.md", "review.md")


def uninstall(keep: bool | None = None):
    """keep: True or False to skip the questions, None to ask."""
    cfg, home = config.load(), app_dir()
    if keep is None:
        print(f"This removes Social Media Salvager, its tools and its speech model from\n  {home}")
        if not yes("Remove it?", False):
            print("Nothing was changed.")
            return
        keep = yes(f"Keep your captures in {cfg.captures_root}?", True)
        if not keep and input('\nThis deletes every capture for good. Type "delete" to confirm: ').strip().lower() != "delete":
            keep = True
            print("Your captures stay.")
    stop()
    set_signin(False)
    if not keep:
        for name in MADE_BY_SMS:
            p = cfg.captures_root / name
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
        for name in ("CLAUDE.md", "AGENTS.md"):
            p = cfg.captures_root / name
            if p.is_file() and p.read_text(encoding="utf-8", errors="replace") == POINTER:
                p.unlink()
        try:
            cfg.captures_root.rmdir()           # only goes when nothing of the person's is left in it
        except OSError:
            pass
    if not (home / "installed-by-sms").exists():   # a developer's copy: never delete a folder we did not make
        print(f"Settings stay in {home}, because the installer did not make that folder.")
        return
    if WINDOWS:
        _remove_from_path(home / "bin")
        # this program is inside the folder: let it end first, then remove the folder
        script = ("$p=" + str(os.getpid()) + "; Wait-Process -Id $p -Timeout 30 -ErrorAction SilentlyContinue; "
                  "for($i=0;$i -lt 20;$i++){ Remove-Item -LiteralPath $env:SMS_REMOVE -Recurse -Force "
                  "-ErrorAction SilentlyContinue; if(-not (Test-Path -LiteralPath $env:SMS_REMOVE)){break}; "
                  "Start-Sleep -Milliseconds 500 }")
        subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                         creationflags=subprocess.CREATE_NO_WINDOW, cwd=os.environ.get("SystemRoot", "C:\\"),
                         env={**os.environ, "SMS_REMOVE": str(home)},
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        for name in (COMMAND, "sms"):
            link = Path.home() / ".local" / "bin" / name
            if link.is_symlink() and str(home) in os.readlink(link):
                link.unlink()
        shutil.rmtree(home, ignore_errors=True)
    print("Social Media Salvager is removed." + (f" Your captures are still in {cfg.captures_root}" if keep else ""))


def _remove_from_path(folder: Path):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
            value, kind = winreg.QueryValueEx(k, "Path")
            kept = [x for x in value.split(";") if x and x.rstrip("\\").lower() != str(folder).lower()]
            winreg.SetValueEx(k, "Path", 0, kind, ";".join(kept))
    except OSError:
        pass
