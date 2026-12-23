"""The local queue: one JSON file the engine writes and the page reads, guarded by locks.

A job moves: ready -> capturing -> captured -> delivered, or to failed."""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import os
import time
import uuid
from pathlib import Path

from .config import WINDOWS, app_dir

STATES = ("ready", "capturing", "captured", "delivered", "failed")


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def replace_file(tmp: Path, dest: Path):
    """os.replace, patient with a reader or a sync client that holds the file for a moment."""
    for i in range(40):
        try:
            os.replace(tmp, dest)
            return
        except PermissionError:
            if i == 39:
                raise
            time.sleep(0.05)


def write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name[:40]}.{os.getpid()}-{uuid.uuid4().hex[:6]}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8", newline="\n")
        replace_file(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def state_dir() -> Path:
    return app_dir() / "state"


def status_path() -> Path:
    return state_dir() / "status.json"


class Lock:
    """A lock the system lets go of by itself if the program stops, so it can never go stale."""

    def __init__(self, name: str, wait: float = 0):
        self.path, self.wait, self.f = state_dir() / f"{name}.lock", wait, None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.path, "a+b")
        end = time.monotonic() + self.wait
        while True:
            try:
                f.seek(0)
                if WINDOWS:
                    import msvcrt
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.f = f
                return True
            except OSError:
                if time.monotonic() >= end:
                    f.close()
                    return False
                time.sleep(0.03)

    def release(self):
        if self.f:
            with contextlib.suppress(OSError):
                self.f.seek(0)
                if WINDOWS:
                    import msvcrt
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
            self.f.close()
            self.f = None

    def __enter__(self):
        if not self.acquire():
            raise TimeoutError("Social Media Salvager is busy; try again in a moment")
        return self

    def __exit__(self, *a):
        self.release()


def read() -> dict:
    d: dict = {}
    for i in range(40):
        try:
            d = json.loads(status_path().read_text(encoding="utf-8"))
            break
        except FileNotFoundError:
            break
        except (PermissionError, ValueError):
            if i == 39:
                raise
            time.sleep(0.05)
    d.setdefault("jobs", [])
    d.setdefault("seen_lines", [])
    d.setdefault("aliases", {})
    return d


@contextlib.contextmanager
def change():
    """Read, change, write back, with nobody else writing in between."""
    with Lock("store", wait=20):
        d = read()
        yield d
        d["updated"] = now()
        write_text(status_path(), json.dumps(d, ensure_ascii=False, indent=1))


def new_job(url: str, note: str, via: str, **kw) -> dict:
    return {"key": uuid.uuid4().hex[:10], "url": url, "note": note, "via": via, "state": "ready",
            "id": "", "source": "", "kind": "", "title": "", "author": "", "packet": "",
            "incomplete": False, "missing": [], "reason": "", "detail": "", "attempts": 0, "next_try": "",
            "ack": "", "verdict": "new", "adopt_as": "", "verdict_reason": "", "adopted_to": "", "park_until": "",
            "problem": "", "depth": "standard", "ref": {}, "times": {"ready": now()}, **kw}


def find(d: dict, key: str) -> dict | None:
    """A job by its key, its capture ID, or an unambiguous start of either."""
    for j in d["jobs"]:
        if key and key in (j["key"], j["id"]):
            return j
    hits = [j for j in d["jobs"] if len(key) >= 4 and (j["key"].startswith(key) or j["id"].startswith(key))]
    return hits[0] if len(hits) == 1 else None


def set_state(key: str, state: str, **kw) -> dict | None:
    assert state in STATES
    with change() as d:
        j = find(d, key)
        if j:
            j["state"] = state
            j["times"][state] = now()
            j.update(kw)
        return j
