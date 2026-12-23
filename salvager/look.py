"""What every page SMS writes shares: the fonts, the mark, the icon and the maker's line.

The pages people keep (history.html, the reading pages) must look the same on any computer, with
SMS closed and nothing fetched, so the fonts and the mark travel inside each page. These are small
Latin cuts; Arabic falls to the system's own font."""
from __future__ import annotations

import base64
import functools
from importlib import resources

LOOK = "2"                      # raise it when the reading pages change, so older ones are rewritten
LINKEDIN = "https://www.linkedin.com/in/hishamalaaedin"
MADE_BY = f'Made by <a href="{LINKEDIN}" rel="noopener noreferrer">Hisham Alaaedin</a>.'


def _b64(*name: str) -> str:
    return base64.b64encode(resources.files("salvager").joinpath("page", *name).read_bytes()).decode()


@functools.cache
def fonts() -> str:
    return "\n".join(f'@font-face{{font-family:"{family}";font-weight:{weight};'
                     f"src:url(data:font/woff2;base64,{_b64('fonts', f'{file}.woff2')}) format(\"woff2\")}}"
                     for family, weight, file in (("Kufam", 700, "kufam-700"), ("IBM Plex Sans", 400, "plex-sans-400"),
                                                  ("IBM Plex Sans", 600, "plex-sans-600")))


@functools.cache
def _mark_uri() -> str:
    return "data:image/svg+xml;base64," + _b64("ha-mark.svg")


def icon() -> str:
    return f'<link rel="icon" type="image/svg+xml" href="{_mark_uri()}">'


def mark() -> str:
    return f'<img class="mark" src="{_mark_uri()}" width="32" height="32" alt="HA, the mark of Hisham Alaaedin">'
