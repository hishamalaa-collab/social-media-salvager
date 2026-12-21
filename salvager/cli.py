"""The command line. Anything it does not know stops with a message; nothing ever runs by accident."""
from __future__ import annotations

import sys
from pathlib import Path

from . import COMMAND, VERSION

HELP = f"""Social Media Salvager {VERSION}
Capture a saved post, then decide: adopt, park or drop.

  {COMMAND}                       open your page and keep checking for new posts
  {COMMAND} <link> ["note"]       capture one link now (put the link in quotes)

  --run                  check TickTick and the drop folder once, now
  --status               what is waiting, in progress or failed
  --review               write review.md: the waiting captures in one file, for a chat that cannot open folders
  --verdict ID adopt "reason" --to "what it becomes and where"
  --verdict ID park  "reason" --until "a date, a project or an event"
  --verdict ID drop  "reason"
  --verdicts FILE        record the verdict lines a chat gave you
  --retry [ID]           try failed captures again (all, or one)
  --dismiss ID           take a failed capture off the list

  --setup                change where captures land, the ending, and the rest
  --setup --captures FOLDER --ending session|agent [--handoff FOLDER] --media frames|all|none --signin yes|no
                         the same answers given at once, without questions (for an AI assistant installing SMS)
  --ticktick             send posts from your phone through TickTick (a guided, five-minute setup)
  --ticktick off         stop reading TickTick; you can still paste links on your page
  --start, --stop        start or stop checking in the background
  --speech-model medium  better transcripts of Arabic dialect (1.5 GB download); small to go back
  --update               get the newest yt-dlp (do this first when a site stops working)
  --diagnose             write a small problem report with no personal content
  --uninstall            remove SMS; you choose whether your captures stay
  --version, --help
"""


def die(msg: str):
    print(msg, file=sys.stderr)
    sys.exit(2)


def _option(args: list[str], name: str) -> str:
    """Take '--name value' out of the arguments."""
    if name not in args:
        return ""
    i = args.index(name)
    if i + 1 >= len(args):
        die(f"{name} needs a value")
    value = args[i + 1]
    del args[i:i + 2]
    return value


def _no_more(args: list[str]):
    if args:
        die(f"Not understood: {' '.join(args)}\nNothing was run. See {COMMAND} --help")


def review_file(cfg) -> Path:
    from . import engine, manage, store
    jobs = engine.waiting(store.read())
    parts = [manage.instruction("SESSION-INSTRUCTION.md", cfg), f"\n\n# The waiting captures ({len(jobs)})\n"]
    for j in jobs:
        p = cfg.packets / j["packet"]
        if p.exists():
            parts.append(f"\n\n<<<<< capture {j['id']} >>>>>\n\n" + p.read_text(encoding="utf-8-sig"))
    out = cfg.captures_root / "review.md"
    store.write_text(out, "".join(parts))
    return out


def print_status(cfg):
    from . import engine, store
    d = store.read()
    for s in store.STATES:
        print(f"  {s:<10} {sum(j['state'] == s for j in d['jobs'])}")
    q = engine.waiting(d)
    print(f"\nWaiting for your verdict: {len(q)}")
    for j in q:
        print(f"  {j['id']}  {j['title'] or j['url']}" + ("  [incomplete]" if j["incomplete"] else "")
              + ("  [back from parking]" if j.get("due") else "") + (f"  [{j['problem']}]" if j["problem"] else ""))
    if d.get("app_problem"):
        print(f"\nPhone app: {d['app_problem']}")
    failed = [j for j in d["jobs"] if j["state"] == "failed"]
    if failed:
        print("\nFailed:")
        for j in failed:
            print(f"  {j['id']}  {j['reason']}" + ("  (will be tried again by itself)" if j["next_try"] else ""))


def main(argv: list[str] | None = None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        _main(args)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
        sys.exit(130)
    except TimeoutError as e:
        die(str(e))


def _main(args: list[str]):
    cmd = args.pop(0) if args else ""
    if cmd in ("--help", "-h", "help", "/?"):
        return print(HELP)
    if cmd in ("--version", "-V"):
        return print(VERSION)

    from . import config, engine, manage, sources, store
    if cmd == "--setup":
        defaults = "--defaults" in args
        if defaults:
            args.remove("--defaults")
        answers = {k: _option(args, f"--{k}") for k in ("captures", "ending", "handoff", "media", "signin")}
        answers = {k: v for k, v in answers.items() if v}
        _no_more(args)
        bad = [f"--{k} {v}" for k, v, ok in (
            ("ending", answers.get("ending"), ("session", "agent")), ("media", answers.get("media"), ("frames", "all", "none")),
            ("signin", answers.get("signin"), ("yes", "no"))) if v and v not in ok]
        if bad:
            die(f"Not understood: {', '.join(bad)}\nNothing was changed. See {COMMAND} --help")
        was_running = manage.stop()
        manage.setup(defaults or bool(answers), answers)
        if was_running:
            manage.start()
        return
    if cmd == "--diagnose":
        _no_more(args)
        return manage.diagnose() and None
    if cmd == "--uninstall":
        keep = True if "--keep-captures" in args else None
        args = [a for a in args if a != "--keep-captures"]
        _no_more(args)
        return manage.uninstall(keep)
    if cmd == "--ticktick":
        off = args == ["off"]
        if args and not off:
            die("--ticktick takes nothing, or off")
        return manage.phone_app("" if off else "ticktick")
    if cmd == "--speech-model":
        sure = "--yes" in args
        args = [a for a in args if a != "--yes"]
        if len(args) != 1:
            die("--speech-model needs small or medium")
        return manage.speech_model(args[0], sure)
    if cmd == "--update":
        _no_more(args)
        return manage.update()
    if cmd == "--stop":
        _no_more(args)
        return print("Stopped." if manage.stop() else "It was not running.")

    known = ("", "--run", "--status", "--review", "--verdict", "--verdicts", "--retry", "--dismiss", "--start", "--service")
    url = None if cmd.startswith("-") else sources.first_url(cmd)
    if cmd not in known and not url:
        die(f"Not understood: {cmd}\nNothing was run. See {COMMAND} --help")
    if not config.is_set_up():
        if cmd == "--service":
            sys.exit(1)
        print("First, a short setup.")
        manage.setup()
    cfg = config.load()

    if url:
        note = " ".join(args)
        if note.startswith("--"):
            die(f"Not understood: {note}\nNothing was run. See {COMMAND} --help")
        job, new = engine.add(url, note)
        if not new:
            v = f", verdict: {job['verdict']}" if job["verdict"] != "new" else ""
            return print(f"Already here: {job['title'] or job['url']} ({job['state']}{v})")
        from . import server
        if server.running():
            return print("In the queue; the page shows it going through.") if _wake(server) else None
        print("Capturing. A video takes about as long as it plays, sometimes less.")
        if not engine.run_once(cfg, say=print):
            print("In the queue; the run already going will take it.")
        return
    if cmd == "":
        return manage.open_page()
    if cmd == "--service":
        _no_more(args)
        from . import server
        return server.serve()
    if cmd == "--start":
        _no_more(args)
        return print("Running in the background." if manage.start() else "It did not start; run --diagnose.")
    if cmd == "--run":
        _no_more(args)
        if not engine.run_once(cfg, say=print):
            return print("Another run is already going; it will take what is new.")
        return print_status(cfg)
    if cmd == "--status":
        _no_more(args)
        engine.read_verdicts(cfg)
        return print_status(cfg)
    if cmd == "--review":
        _no_more(args)
        engine.read_verdicts(cfg)
        n = len(engine.waiting(store.read()))
        if not n:
            return print("Nothing is waiting for a verdict.")
        print(f"{n} waiting capture(s) written to\n  {review_file(cfg)}\nAdd that file to a new chat and say: follow the instruction in this file.")
        return
    if cmd == "--verdict":
        to, until = _option(args, "--to"), _option(args, "--until")
        if len(args) != 3:
            die(f"--verdict needs an ID, adopt, park or drop, and a reason in quotes. See {COMMAND} --help")
        try:
            v = engine.give_verdict(cfg, args[0], args[1], args[2], to, until)
        except ValueError as e:
            die(f"Not recorded: {e}")
        return print(f"Recorded: {v['verdict']}")
    if cmd == "--verdicts":
        if len(args) != 1 or not Path(args[0]).is_file():
            die("--verdicts needs a text file")
        return print("\n".join(engine.paste_verdicts(cfg, Path(args[0]).read_text(encoding="utf-8-sig"))))
    if cmd in ("--retry", "--dismiss"):
        if len(args) > 1 or (cmd == "--dismiss" and not args):
            die(f"{cmd} takes one ID")
        with store.change() as d:
            j = store.find(d, args[0]) if args else None
            failed = [x for x in d["jobs"] if x["state"] == "failed" and (not args or x is j)]
            for x in failed:
                if cmd == "--dismiss":
                    d["jobs"].remove(x)
                else:
                    x.update(state="ready", attempts=0, next_try="", reason="", detail="")
        if not failed:
            return print("No failed capture matches.")
        if cmd == "--dismiss":
            return print("Taken off the list.")
        if not engine.run_once(cfg, say=print):
            print("In the queue; the run already going will take it.")


def _wake(server) -> bool:
    """Nudge the running service. The item is already safe in the queue, so a miss costs two minutes at most."""
    try:
        server.tell("/api/retry", {})
    except Exception:
        pass
    return True
