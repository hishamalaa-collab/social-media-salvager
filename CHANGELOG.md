# Changelog

## 1.0.0 (25/12/2026)

First release.

- Captures videos (TikTok, YouTube, Instagram, Facebook, X), web pages, public LinkedIn posts and screenshots into one capture format, `sms/1`.
- From the phone: TickTick, the only phone route (each person signs in with their own account; SMS ticks the task when the capture is in). On the computer: links from the page or the command line, and screenshots from a drop folder. There is no file for the phone to write, so nothing can clash in a sync.
- Three capture depths: brief, standard (default) and full.
- A run ends with `N in, N filed, N failed` and how many wait to be decided. SMS never asks for a decision.
- `history.html` in the captures folder: the full record of every capture, newest first, with where it stands, the decision and what was made, and a readable page for each capture. With a search box.
- `INSTALL-WITH-CLAUDE.md`: say "install SMS" to Claude Code or another coding agent. It shows the same list, waits for your yes, starts SMS, does a first capture with you and shows you the result. Both install routes end with SMS running and its page open on one next step.
- Three ways to use a capture: read it, take it to any AI session with a runbook, or hand it to your always-on agent. You say at setup which one you will mostly use; it only sets what your page shows first, and you can switch any time.
- Five decisions, one tap each on the page: adopt, adopt with a fix, adopt as reference, park, drop. Captures parked until a date come back by themselves.
- Speech in English and Arabic, with a choice of two models: `small` by default, `medium` for Arabic dialect.
- A local page, an installer that shows every size first, and `--update`, `--diagnose` and `--uninstall`.

Not in this version: a webhook for hosted agents, a connector (MCP), and other speech engines (whisper.cpp, Ollama, OpenAI Whisper).
