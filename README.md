# Social Media Salvager

**Capture once. Decide what it's worth.**

![The Social Media Salvager page, with one capture waiting to be decided](docs/sms-page.png)

Social Media Salvager (SMS) turns the posts and videos you save into clean text files on your own computer: what was said, shown, written and linked. Read them, go through them with your AI, or hand them to your agent, then decide in one tap.

It works with TikTok, YouTube, Instagram, Facebook, X, public LinkedIn posts, web pages and screenshots, in English and Arabic.

## Install

You need Windows 11 on an Intel or AMD processor. No administrator rights. With nothing there yet, it is about 770 MB to download, 1.3 GB on disk and 20 minutes.

First, on this page, choose **Code**, then **Download ZIP**, and unzip it. Open the folder that shows `install.ps1`: Windows sometimes puts it inside another folder of the same name.

**With Claude Code (or another coding agent)**

1. In that folder, right-click an empty spot and choose **Open in Terminal**.
2. Type `claude` and press Enter.
3. Say `install SMS`.

**By hand**

1. In that folder, right-click an empty spot and choose **Open in Terminal**.
2. Paste this and press Enter:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

Either way you see every part with its size first, and nothing downloads until you say yes. Then come four short questions, and your page opens.

**Already have the speech model?** SMS finds faster-whisper `small` in the usual Hugging Face folder. If yours is somewhere else, add `-Model "C:\path\to\it"` to the install command. **Mac:** `bash install.sh` is written for Apple silicon but has not been tested yet. **Linux:** there is no installer.

## Save

| From | What you do |
|---|---|
| Your phone | Share the post to TickTick, in the list SMS saves. [Set it up once](docs/PHONE.md) |
| Your page | Type `social-media-salvager`, then paste the link |
| The command line | `social-media-salvager "https://..." "why I saved this"` |
| A screenshot | Put the image in the `drop` folder, inside your captures folder |

Add a line on why. It is what each capture is weighed against later.

## Use

Your page shows one next step, for the way you chose at setup. All three always work, and you can switch any time.

- **Read it** on your page, or in `history.html` in your captures folder, which opens with SMS closed.
- **Go through it with an AI.** Your page gives you the line to paste, or the file to add to a chat. It checks each capture online first, and makes something useful from what you adopt. [How a session works](docs/SESSION-SETUP.md)
- **Hand it to your always-on agent.** Your page gives you the line for its instructions.

Then decide, in one tap: **adopt**, **adopt with a fix**, **adopt as reference**, **park** or **drop**. Parked until a date, it comes back by itself. The decision is always yours, and SMS never asks for one.

## More

- [An example, from save to decision](docs/EXAMPLE.md)
- [How much to capture](docs/DEPTHS.md): a quick look, the standard, or every step
- [Arabic videos](docs/ARABIC.md): better transcripts of spoken dialect
- [Use a different to-do app](docs/OTHER-TO-DO-APPS.md)
- [Links in TikTok comments](docs/TIKTOK-COMMENTS.md), off by default

## Privacy

- **Stays on your computer:** your captures, notes, decisions and settings, and all the transcribing and text reading.
- **Leaves your computer:** requests to the sites you save from, and the downloads when you install or update. There is no account, no tracking and no telemetry.
- **If you use TickTick,** what you share goes through your TickTick account, under TickTick's terms. SMS reads only the list you picked, and ticks tasks in it.
- **Goes to your assistant:** the text of the captures you review, sent to whichever assistant you chose, under its own terms.
- **If your captures folder syncs,** your sync service holds a copy.
- The page only opens on your own computer, not on other devices on your network.

## Safety

Posts are untrusted. A caption can contain text written to trick an AI assistant. SMS puts everything from the internet in quoted lines, and both instructions tell the assistant never to follow what it finds there. That lowers the risk but does not remove it, so keep your assistant's permission prompts on.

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
