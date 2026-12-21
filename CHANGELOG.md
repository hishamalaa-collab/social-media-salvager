# Changelog

## 1.0.0 (25/12/2026)

First release.

- Captures videos (TikTok, YouTube, Instagram, Facebook, X), web pages, public LinkedIn posts and screenshots into one packet format, `sms/1`.
- From the phone: TickTick, the only phone route (each person signs in with their own account; SMS ticks the task when the capture is in). On the computer: links from the page or the command line, and screenshots from a drop folder. There is no file for the phone to write, so nothing can clash in a sync.
- Three capture depths: brief, standard (default) and full.
- `history.html` in the captures folder: every capture and its verdict, newest first, with a search box.
- `INSTALL-WITH-CLAUDE.md`: an AI assistant can run the install, showing the same list and waiting for your yes.
- Two endings: your always-on agent, or a chat or coding session.
- Three verdicts: adopt, park, drop. Captures parked until a date come back by themselves.
- Speech in English and Arabic, with a choice of two models: `small` by default, `medium` for Arabic dialect.
- A local page, an installer that shows every size first, and `--update`, `--diagnose` and `--uninstall`.

Not in this version: a webhook for hosted agents, a connector (MCP), and other speech engines (whisper.cpp, Ollama, OpenAI Whisper).
