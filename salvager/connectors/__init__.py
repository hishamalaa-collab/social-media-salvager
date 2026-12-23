"""Phone routes through a to-do app. SMS needs only three things from the app:

1. the open tasks in one list,
2. each task's note (and its tags, if it has them),
3. a way to mark a task done.

A connector is a module in this folder with a class that has the methods below, and an entry
in CONNECTORS. `ticktick.py` is the worked example. Every connector keeps its own sign-in in
the app folder (never in the captures folder, which may sync), and ships with no keys of
anyone's: each person registers their own app with the service and signs in with their own
account.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Task:
    ref: str                # the task's ID in the app, to mark it done later
    title: str
    note: str
    tags: list = field(default_factory=list)


class SignInNeeded(Exception):
    """The app no longer accepts the saved sign-in. The message says what to run."""


class Connector:
    name = ""               # as the person reads it: "TickTick"
    key = ""                # as stored in the settings and on the command line: "ticktick"

    def is_set_up(self) -> bool:
        raise NotImplementedError

    def open_tasks(self) -> list[Task]:
        """The open tasks in the person's chosen list. Raises SignInNeeded or OSError."""
        raise NotImplementedError

    def mark_done(self, ref: str) -> None:
        """Tick the task, so it stays in the app as the person's history."""
        raise NotImplementedError

    def setup(self) -> None:
        """The guided first sign-in, run from the terminal."""
        raise NotImplementedError

    def list_name(self) -> str:
        """The list the person shares to, for the steps on the page."""
        return ""

    def describe(self) -> str:
        """One line for the problem report, with no names, keys or list titles in it."""
        raise NotImplementedError


def get(key: str) -> Connector | None:
    if key == "ticktick":
        from .ticktick import TickTick
        return TickTick()
    return None


CONNECTORS = {"ticktick": "TickTick"}
