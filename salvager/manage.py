"""Setup, the background service, updates, the problem report and uninstall."""
from __future__ import annotations

import os
import platform
import re
import shlex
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


def ask(question: str, options: list[tuple[str, str]], default: str, under: str = "") -> str:
    print(f"\n{question}")
    for i, (_, text) in enumerate(options, 1):
        print(f"  {i}. {text}")
    if under:
        print(f"  {under}")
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
    """Both runbooks beside the captures, with the real paths in them, every time: any capture can go
    to a session or to an agent, whatever the page shows first. Coding tools read CLAUDE.md and
    AGENTS.md by themselves; a pointer the person already has is left alone."""
    root, made = cfg.captures_root, []
    for name in ("SESSION-INSTRUCTION.md", "AGENT-INSTRUCTION.md"):
        store.write_text(root / name, instruction(name, cfg))
        made.append(name)
    for pointer in ("CLAUDE.md", "AGENTS.md"):
        if not (root / pointer).exists():
            store.write_text(root / pointer, POINTER)
            made.append(pointer)
    return made


POINTER = ("This folder holds posts captured by Social Media Salvager.\n"
           "When I ask to go through my captures, read SESSION-INSTRUCTION.md in this folder and follow it.\n")


USES = [("read", "Read them myself"),
        ("ai", "Go through them with an AI: Claude, ChatGPT or another (suggested)"),
        ("agent", "Hand them to my always-on agent")]


def setup(defaults: bool = False, answers: dict | None = None):
    """answers: the setup answers given as options instead of questions (use, captures, ending,
    handoff, media, signin)."""
    cfg = config.load()
    d = cfg.data
    first = not config.is_set_up()
    a = answers or {}
    if a.get("captures"):
        d["captures_dir"] = str(Path(a["captures"]).expanduser().resolve())
    if a.get("handoff"):
        d["handoff_dir"] = str(Path(a["handoff"]).expanduser().resolve())
    for k in ("use", "ending", "media"):
        if a.get(k):
            d[k] = a[k]
    if a.get("signin"):
        d["start_at_signin"] = a["signin"] == "yes"
    if not defaults:
        print("\nFour short questions. Press Enter to take the answer in brackets.")
        d["use"] = ask("1 of 4. How will you mostly use your captures?", USES, cfg.use,
                       "This only sets what SMS shows you first. You can switch any time.")
        d["captures_dir"] = ask_folder("2 of 4. Where should your captures land?", d["captures_dir"])
        d["phone_app"] = ask("3 of 4. Do you want to send posts from your phone?", [
            ("ticktick", "Yes, through TickTick, a free to-do app (about 10 to 15 minutes, once)"),
            ("", "Not now: I will paste links on this computer")],
            d.get("phone_app") or "ticktick")
        d["start_at_signin"] = yes("4 of 4. Start checking by itself when you sign in to this computer?",
                                   d["start_at_signin"] or first)
    Path(d["captures_dir"]).expanduser().mkdir(parents=True, exist_ok=True)
    config.save(cfg)
    engine.make_folders(cfg)
    if cfg["ending"] == "agent":
        cfg.handoff.mkdir(parents=True, exist_ok=True)
    write_instructions(cfg)
    if d.get("phone_app") and not defaults:
        from . import connectors
        app = connectors.get(d["phone_app"])
        if app.is_set_up():
            print(f"\n{app.name} is already connected. To connect it again: {COMMAND} --{app.key}")
        else:
            connect_phone_app(cfg)
    set_signin(bool(d["start_at_signin"]))
    print(f"\nSMS is set up. Your captures land in {cfg.captures_root}")


# ------------------------------------------------------------------ what the page offers next

def _ps(s: str) -> str:
    """A PowerShell string in double quotes, with everything PowerShell would act on made plain.
    It treats curly double quotes as quotes too."""
    return '"' + re.sub('([`$"\u201c\u201d\u201e])', r"`\1", s) + '"'


def use_lines(cfg: config.Config) -> dict:
    """The lines the page offers behind its Copy buttons, with this person's real folder in them."""
    root, say = str(cfg.captures_root), "Let's go through my captures"
    if WINDOWS:
        # cd reads [ ] as a pattern, so a folder with brackets needs the literal form
        go, ask_ai = ("cd -LiteralPath " if re.search(r"[\[\]]", root) else "cd ") + _ps(root) + "; ", _ps(say)
    else:
        go, ask_ai = f"cd {shlex.quote(root)} && ", f'"{say}"'
    return {"terminal": "PowerShell" if WINDOWS else "Terminal",
            "claude": f"{go}claude {ask_ai}", "codex": f"{go}codex {ask_ai}",
            "chat": "Follow the instruction in this file.",
            "agent": f'Read "{cfg.captures_root / "AGENT-INSTRUCTION.md"}" and follow it.'}


REVIEW_AT_MOST = 10


def review_file(cfg: config.Config) -> tuple[Path, int, int]:
    """review.md: the runbook, then the ten oldest captures waiting to be decided.
    Returns (the file, how many are in it, how many are left after them)."""
    everything = engine.waiting(store.read())
    jobs, left = everything[:REVIEW_AT_MOST], max(0, len(everything) - REVIEW_AT_MOST)
    parts = [instruction("SESSION-INSTRUCTION.md", cfg),
             f"\n\n# The waiting captures ({len(jobs)} in this file"
             + (f", {left} more waiting after these)\n" if left else ")\n")]
    for j in jobs:
        p = cfg.packets / j["packet"]
        if p.exists():
            parts.append(f"\n\n<<<<< capture {j['id']} >>>>>\n\n" + p.read_text(encoding="utf-8-sig"))
    out = cfg.captures_root / "review.md"
    store.write_text(out, "".join(parts))
    return out, len(jobs), left


def open_folder(cfg: config.Config):
    """Show the captures folder from the settings, and nothing else, in the file manager."""
    root = cfg.captures_root.resolve()
    if not root.is_dir():
        raise ValueError("Your captures folder cannot be found.")
    if WINDOWS:
        os.startfile(root)
    else:
        subprocess.Popen(["open" if MAC else "xdg-open", str(root)])


def connect_phone_app(cfg: config.Config) -> bool:
    """The guided sign-in for the chosen to-do app. If it does not finish, links can still be pasted
    on the computer, and the person can try again later."""
    from . import connectors
    app = connectors.get(cfg["phone_app"])
    try:
        app.setup()
        return True
    except SystemExit as e:
        print(f"\n{e}")
    except (OSError, connectors.SignInNeeded) as e:
        print(f"\n{app.name} could not be set up just now ({type(e).__name__}).")
    cfg.data["phone_app"] = ""
    config.save(cfg)
    print(f"For now, paste links into your page on this computer. Try {app.name} again later with: {COMMAND} --{app.key}")
    return False


def phone_app(key: str):
    """--ticktick, or --ticktick off."""
    cfg = config.load()
    if not config.is_set_up():
        print("First, a short setup.")
        setup()
        cfg = config.load()
    if not key:
        cfg.data["phone_app"] = ""
        config.save(cfg)
        return print("SMS no longer reads your to-do app. You can still paste links into your page. "
                     "Your sign-in stays saved until you uninstall.")
    cfg.data["phone_app"] = key
    if connect_phone_app(cfg):
        config.save(cfg)
        with store.change() as d:
            d["app_problem"] = ""
    else:
        sys.exit(1)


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
    print(f"Your page is open in your browser: {url}\nSMS keeps checking for new posts after you close it.")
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


# The two speech models, pinned to one revision each, with each file's fingerprint and size
MODELS = {
    "small": ("536b0662742c02347bc0e980a01041f333bce120", {
        "config.json": ("b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828", 2370),
        "tokenizer.json": ("fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab", 2203239),
        "vocabulary.txt": ("34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913", 459861),
        "model.bin": ("3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671", 483546902)}),
    "medium": ("08e178d48790749d25932bbc082711ddcfdfbc4f", {
        "config.json": ("3622a2ddc41ec0e0fd4e68c13c6830f03b90c38d89aaad184de02c8c642cf807", 2257),
        "tokenizer.json": ("fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab", 2203239),
        "vocabulary.txt": ("34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913", 459861),
        "model.bin": ("9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae", 1527906378)}),
}


def _get_checked(url: str, dest: Path, sha: str, size: int):
    import hashlib
    import urllib.request
    if dest.is_file() and dest.stat().st_size == size:
        h = hashlib.sha256()
        with dest.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        if h.hexdigest() == sha:
            return
    part, h, got = dest.with_name(dest.name + ".part"), hashlib.sha256(), 0
    req = urllib.request.Request(url, headers={"User-Agent": f"social-media-salvager/{VERSION}"})
    with urllib.request.urlopen(req, timeout=60) as r, part.open("wb") as out:
        for block in iter(lambda: r.read(1 << 20), b""):
            out.write(block)
            h.update(block)
            got += len(block)
            if size > 50_000_000:
                print(f"\r  {dest.name}: {got / 1e6:,.0f} of {size / 1e6:,.0f} MB", end="", flush=True)
    if size > 50_000_000:
        print()
    if got != size or h.hexdigest() != sha:
        part.unlink(missing_ok=True)
        raise OSError(f"{dest.name} is not the file expected (checksum)")
    os.replace(part, dest)


def speech_model(size: str, assume_yes: bool = False):
    """Switch between the small and medium speech models, downloading one if it is not here."""
    if size not in MODELS:
        sys.exit(f"Choose small or medium, not {size}.")
    cfg = config.load()
    folder = app_dir() / "models" / size
    revision, files = MODELS[size]
    have = config.is_model(folder) or (size == "small" and config.find_model(config.Config(
        {**cfg.data, "speech": {**cfg["speech"], "model": "small", "model_dir": ""}})))
    if not have:
        total = sum(n for _, n in files.values()) / 1e6
        print(f"The {size} speech model is a {total:,.0f} MB download and takes {total:,.0f} MB on disk.")
        if size == "medium":
            print("It usually reads Arabic dialect better than small, and it transcribes more slowly.")
        if not assume_yes and not yes("Download it?", False):
            return print("Nothing was changed.")
        folder.mkdir(parents=True, exist_ok=True)
        base = f"https://huggingface.co/Systran/faster-whisper-{size}/resolve/{revision}/"
        try:
            for name, (sha, n) in files.items():
                _get_checked(base + name, folder / name, sha, n)
        except OSError as e:
            sys.exit(f"The download stopped: {e}. Run the same command again; finished files are kept.")
    was_running = stop()
    cfg["speech"]["model"] = size
    cfg["speech"]["model_dir"] = ""
    config.save(cfg)
    if was_running:
        start()
    print(f"Speech model: {size}. New captures use it.")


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
           f"speech model: {cfg['speech'].get('model') or 'small'}, {'found' if config.find_model(cfg) else 'not found'}", "",
           f"Use: {cfg.use} · media: {cfg['media']} · starts at sign-in: {cfg['start_at_signin']} · "
           f"TikTok comments: {cfg['sources'].get('tiktok_comments')}",
           f"Phone app: {_app_line(cfg)}",
           f"Service running: {server.running()}",
           "Captures: {waiting} waiting to be decided, {active} in progress, {failed} failed, {decided} decided".format(**engine.tally(d)), "",
           "Last errors:", *([scrub(x) for x in errors] or ["none"])]
    p = store.state_dir() / "problem-report.txt"
    store.write_text(p, "\n".join(out) + "\n")
    print("\n".join(out) + f"\n\nSaved as {p}")
    return p


def _app_line(cfg) -> str:
    from . import connectors
    app = connectors.get(cfg["phone_app"]) if cfg["phone_app"] else None
    problem = store.read().get("app_problem", "")
    return (app.describe() if app else "none (links are pasted on this computer)") + (f"; problem: {scrub(problem)}" if problem else "")


# ------------------------------------------------------------------ uninstall

MADE_BY_SMS = ("history.html", "captures", "drop", "handoff", "AGENT-INSTRUCTION.md", "SESSION-INSTRUCTION.md", "review.md")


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
