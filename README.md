# Social Media Salvager

**Capture once. Your agent or your session catches it. You decide what it's worth.**

You save posts and videos that look useful, then never go back to them. Social Media Salvager (SMS) turns each one into a clean text file on your own computer: what was said, shown, written and linked, and where it came from. Then it waits for your verdict:

- **Adopt:** put it to use now. You say what it becomes and where it goes.
- **Park:** keep it, with a reason and something that brings it back. If that is a date, it comes back by itself.
- **Drop:** a gimmick, or not for you. One line on why, and it leaves the queue. The record stays.

It works with TikTok, YouTube, Instagram, Facebook, X, public LinkedIn posts, web pages and screenshots, in English and Arabic.

## Install

You need Windows 11 on an Intel or AMD processor, and an internet connection. You do not need administrator rights.

1. On this page, choose **Code**, then **Download ZIP**, and unzip it.
2. Open the unzipped folder, right-click an empty spot and choose **Open in Terminal**.
3. Run:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

Before anything downloads, you see every part with its download size and its space on disk. Tools you already have are marked "found, skipping". With nothing there yet, it is about 770 MB to download and 1.3 GB on disk. Then you answer yes or no.

After that come a few questions: where your captures land, who goes through them with you, what to keep, and whether SMS starts when you sign in. Press Enter to accept a suggestion.

**Already have the speech model?** SMS uses faster-whisper `small` and finds it in the usual Hugging Face folder. If yours is somewhere else, add `-Model "C:\path\to\it"` to the install command.

**Mac:** `bash install.sh` is written for Apple silicon but has not been tested yet. **Linux:** there is no installer.

## Save something

| How | What you do |
|---|---|
| Command | `social-media-salvager "https://..." "why I saved this"` |
| Page | Type `social-media-salvager`, then paste the link |
| Inbox file | Add a line to `inbox.md` in your captures folder: `https://... \| why I saved this` |
| Screenshot | Put the image in the `drop` folder. SMS moves it in with your captures |
| Phone | See [Share from your phone](docs/PHONE.md) |

Always put the link in quotes on the command line. If `sms` was free on your computer, it works as a short name for the command.

The note matters: it is what each capture is weighed against later.

## Your page

`social-media-salvager` opens a page on your own computer. It shows what is ready, capturing, captured, delivered or failed, and the next capture that waits for your verdict. Close it and SMS keeps checking your inbox every two minutes. `social-media-salvager --stop` stops it.

If SMS could only get part of a post, the capture is marked **incomplete** and names what is missing.

## Two endings

Pick one at setup, and change it any time with `--setup`.

**A session you open when you want.** Claude, ChatGPT, Claude Code, Codex or Antigravity goes through the waiting captures with you, one by one. See [Set up the decider session](docs/SESSION-SETUP.md).

**Your own always-on agent.** SMS puts each packet in a folder your agent watches. Paste `AGENT-INSTRUCTION.md`, which setup puts in your captures folder, into your agent. A packet counts as delivered only when the agent has acknowledged it. If the agent is off, packets wait.

Either way, the verdict is yours. Neither the script nor the assistant decides.

## An example, from save to verdict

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
state: delivered
incomplete: false
verdict: new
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

Your assistant, or you on the page, weighs it against your note. You like the idea but want to try it on a recording of your own first, so you park it:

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

## Privacy

- **Stays on your computer:** your captures, notes, verdicts and settings, and all the transcribing and text reading.
- **Leaves your computer:** requests to the sites you save from, and the downloads when you install or update. There is no account, no tracking and no telemetry.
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
