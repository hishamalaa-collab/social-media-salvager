# Social Media Salvager

**Capture once, quietly. Then read it, take it to any AI session, or hand it to your agent.**

You save posts and videos that look useful, then never go back to them. Social Media Salvager (SMS) quietly turns each one into a clean text file on your own computer: what was said, shown, written and linked, and where it came from. It reports what came in, what was filed and what failed, and how many wait to be decided. It never asks you to decide.

When you do decide, one tap records it: **adopt**, **adopt with a fix**, **adopt as reference**, **park** or **drop**. Parked until a date, it comes back by itself.

It works with TikTok, YouTube, Instagram, Facebook, X, public LinkedIn posts, web pages and screenshots, in English and Arabic.

## Install

You need Windows 11 on an Intel or AMD processor, and an internet connection. You do not need administrator rights. With nothing there yet, it is about 770 MB to download and 1.3 GB on disk, and about 20 minutes.

### With Claude Code (or another coding agent)

1. On this page, choose **Code**, then **Download ZIP**, and unzip it.
2. Open Claude Code, Codex or another coding agent in the unzipped folder and say `install SMS`.

It follows [INSTALL-WITH-CLAUDE.md](INSTALL-WITH-CLAUDE.md): it checks what you already have, shows you every part with its download size and space on disk, and waits for your yes. Then it asks the setup questions, starts SMS, does a first capture with you and shows you the result. A Claude chat on its own cannot open a folder: without a coding agent, install by hand.

### By hand, with PowerShell

1. On this page, choose **Code**, then **Download ZIP**, and unzip it.
2. Open the unzipped folder, right-click an empty spot and choose **Open in Terminal**.
3. Run:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

Before anything downloads, you see every part with its download size and its space on disk. Tools you already have are marked "found, skipping". Then you answer yes or no.

After that come a few questions: where your captures land, who goes through them with you, whether you want to send posts from your phone (through TickTick), what to keep, and whether SMS starts when you sign in. Press Enter to accept a suggestion. At the end, SMS starts and its page opens.

**Already have the speech model?** SMS uses faster-whisper `small` and finds it in the usual Hugging Face folder. If yours is somewhere else, add `-Model "C:\path\to\it"` to the install command.

**Mac:** `bash install.sh` is written for Apple silicon but has not been tested yet. **Linux:** there is no installer.

## Save something

| How | What you do |
|---|---|
| Command | `social-media-salvager "https://..." "why I saved this"` |
| Page | Type `social-media-salvager`, then paste the link |
| Phone, through TickTick | Share the post to your TickTick list, with why you saved it in the description. SMS captures it and ticks the task. See [Share from your phone](docs/PHONE.md) |
| Screenshot | On your computer, put the image in the `drop` folder. SMS moves it in with your captures |

Always put the link in quotes on the command line. If `sms` was free on your computer, it works as a short name for the command.

The note matters: it is what each capture is weighed against later.

## How much to capture

Each capture has a depth. You do not have to choose: **standard** is the default. To choose, start your note with `brief` or `full`, or put `#brief` or `#full` anywhere in it. In TickTick, a tag `brief` or `full` works too. The depth word is taken out of the note.

| Depth | What SMS keeps | What the assistant does | Use it for |
|---|---|---|---|
| **standard** | The words: caption, transcript, text on screen, links. Four stills from a video | Covers the main points | Most things |
| **brief** | The words, without stills or text read off the screen | Keeps it to a few short lines | A quick "is this anything?" |
| **full** | Everything in standard, with twelve stills and twice the screen reading | Goes through every step, keeping numbers, names and settings | A tutorial you will follow step by step |

For example:

```
social-media-salvager "https://www.tiktok.com/@someone/video/123" "a new way to plan the week"
social-media-salvager "https://www.tiktok.com/@someone/video/123" "brief: is this tool real?"
social-media-salvager "https://www.youtube.com/watch?v=abc" "full: the setup steps for my own server"
```

The packet records the depth (`depth: full`), and the instructions tell your assistant what each one means.

## Your page

`social-media-salvager` opens a page on your own computer. It shows how many captures wait to be decided, what is in progress or failed, and each capture with a way to read it and five boxes: adopt, adopt with a fix, adopt as reference, park or drop. One tap records a decision, and you can change it. A short optional line follows the tap; leaving it empty is fine. Close it and SMS keeps checking TickTick and the drop folder every two minutes. `social-media-salvager --stop` stops it.

If SMS could only get part of a post, the capture is marked **incomplete** and names what is missing.

## Your history

`history.html`, in your captures folder, is the full record, newest first: every item with its title, where it came from, who made it, the date and why you shared it; where it stands (in progress, failed with the reason, waiting, or decided); and the decision with its date, its line and a link to what was made. Each capture links to a readable page with its caption, everything that was said, the words on screen, the links and the stills. SMS rewrites it after every capture, failure and decision, including those a session or agent writes. It is one file that needs nothing else: it opens with SMS closed, and on your phone if your captures folder syncs. Nothing in it is fetched from the internet; the titles link to the original posts.

## Three ways to use a capture

Every capture is ready for all three. Nothing is chosen at setup.

1. **Read it** on your page, or in `history.html` with SMS closed.
2. **Take it to any AI session.** Open Claude Code, Codex, Antigravity or another assistant in your captures folder and say "Let's go through my captures". It follows `SESSION-INSTRUCTION.md`: it checks each capture online first, gives you a list, goes through up to ten with you, and makes something useful from what you adopt (a brief, a guide or a skill) in an `adopted` folder. For a chat that cannot open folders, `social-media-salvager --review` writes `review.md` to add to it. See [Set up a session](docs/SESSION-SETUP.md).
3. **Hand it to your always-on agent.** Point it at `AGENT-INSTRUCTION.md` in your captures folder. It works the same way and writes the decision into the capture, and SMS picks it up.

Whoever helps, the decision is yours.

If you would rather check by hand than in the background: `social-media-salvager --run`.

## An example, from save to decision

You save an article about pulling numbers out of a screen recording:

```
social-media-salvager "https://simonwillison.net/2024/Oct/17/video-scraping/" "a way to pull numbers out of screen recordings"
```

SMS writes a packet, a plain text file you can open anywhere. Shortened, it looks like this:

```markdown
---
schema: sms/1
id: "web:1f92fa087c83"
source: web
url: "https://simonwillison.net/2024/Oct/17/video-scraping/"
author: "Simon Willison"
note: "a way to pull numbers out of screen recordings"
depth: standard
state: delivered
incomplete: false
verdict: new
adopt_as: ""
verdict_reason: ""
adopted_to: ""
park_until: ""
---

**Why I saved this:** a way to pull numbers out of screen recordings

## Page text
> The other day I found myself needing to add up some numeric values
> that were scattered across twelve different emails.
> ...
```

Your assistant checks it and weighs it against your note. You like the idea but want to try it on a recording of your own first, so you park it, with one tap on the page or through the session:

```yaml
verdict: park
verdict_reason: "worth testing on a real recording"
park_until: "15/01/2027"
```

It leaves the queue, and on 15/01/2027 it comes back.

## Arabic videos

Transcripts of spoken Arabic dialect, Egyptian for example, are rough with the default speech model, `small`: you get the gist, but some words come out wrong. If you mainly save Arabic, switch to the larger `medium` model. It is a 1.5 GB download, takes 1.5 GB on disk, and transcribes more slowly:

```
social-media-salvager --speech-model medium
```

To go back, run `social-media-salvager --speech-model small`. Text on screen and in screenshots is read separately, and is not affected.

## Use a different to-do app

TickTick is the only phone route built in. SMS needs only three things from a to-do app to use it instead:

1. read the open tasks in one list,
2. read each task's note (and its tags, if it has them),
3. mark a task done.

Most to-do apps with a public API can do all three. Adding one is a small piece of Python in `salvager/connectors/`. The TickTick connector, `salvager/connectors/ticktick.py`, is the worked example; the steps are:

1. Make `salvager/connectors/yourapp.py` with a class built on `Connector` (in `salvager/connectors/__init__.py`), giving it `open_tasks`, `mark_done`, `is_set_up`, `setup` and `describe`.
2. In `setup`, have each person register their own app with the service and sign in with their own account. Keep the sign-in in a file in the SMS app folder, never in the captures folder, and ship no keys.
3. Raise `SignInNeeded` with a plain sentence when the service refuses the sign-in, so SMS can say so on `--status`.
4. Add it to `get` and `CONNECTORS` in `salvager/connectors/__init__.py`, and a `--yourapp` command in `salvager/cli.py` like `--ticktick`.
5. Test it with a stand-in, as `FakeApp` does in `tests/test_salvager.py`.

Only TickTick is built in.

## Privacy

- **Stays on your computer:** your captures, notes, decisions and settings, and all the transcribing and text reading.
- **Leaves your computer:** requests to the sites you save from, and the downloads when you install or update. There is no account, no tracking and no telemetry.
- **If you use TickTick,** what you share goes through your TickTick account, under TickTick's terms. SMS reads only the list you picked, and ticks tasks in it.
- **Goes to your assistant:** the text of the packets you review, sent to whichever assistant you chose, under its own terms.
- **If your captures folder syncs,** your sync service holds a copy.
- The page only opens on your own computer, not on other devices on your network.

## Safety

Posts are untrusted. A caption can contain text written to trick an AI assistant. SMS puts everything from the internet in quoted lines, and both instructions tell the assistant never to follow what it finds there. That lowers the risk but does not remove it, so keep your assistant's permission prompts on.

## TikTok comments

Creators often put the promised link in a comment. SMS can read the first page of comments and keep links from the creator's own or pinned ones. **This is switched off.** It uses an address TikTok's website uses but does not document, so it may stop working, and TikTok may not welcome it. Turning it on is your call: set `tiktok_comments = true` under `[sources]` in `%LOCALAPPDATA%\SocialMediaSalvager\config.toml`.

## Your responsibility

Only capture what you have the right to download, and follow the law and each platform's terms.

## When something breaks

Platforms change often. First run:

```
social-media-salvager --update
```

This installs the newest version of yt-dlp, the part that downloads videos, straight from its publisher. Unlike the installer, it does not check the download against a fixed fingerprint, because yt-dlp changes too often to pin one.

SMS never logs in, so private posts fail, with the reason shown. For those, save a screenshot in the drop folder.

`social-media-salvager --diagnose` writes a small report with versions and recent errors, and no links, names or folders. Read it before you share it.

`social-media-salvager --help` lists every command.

## Remove it

```
social-media-salvager --uninstall
```

It asks whether your captures stay.

## Support

Free, as is, no support. Issues welcome, replies not promised.

Version 1.0.0. See the [changelog](CHANGELOG.md). [MIT license](LICENSE). The tools it installs, and the fonts on the page, have their own licenses.

## Where it came from

Hisham Alaaedin built this for himself, as part of the workspace he runs with AI agents, because useful things he saved kept getting lost. This is that tool, cleaned up to share.
