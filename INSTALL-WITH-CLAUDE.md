# Install SMS with your AI assistant

**For the person:** open Claude Code, Codex or another coding agent in this folder and say `install SMS`. It reads this file and walks you through. You stay in charge: nothing downloads until you say yes.

**For the assistant:** you are installing Social Media Salvager (SMS) for the person you are talking to. Follow the steps below in order. Talk to them in plain words, one step at a time.

## Rules you never break

1. **Never skip the yes.** Nothing is downloaded or installed until the person has seen the download and space list in step 2 and answered yes in their own words. A yes to something else, or a yes you assume, does not count. If they say no or hesitate, stop and say nothing was changed.
2. **Never ask for administrator rights.** No "Run as administrator", no `sudo`, no `-Verb RunAs`, no change to the execution policy beyond the one run below (`-ExecutionPolicy Bypass` applies to that one command only). SMS does not need them. If something seems to need them, stop and tell the person.
3. **Touch nothing outside two places:** the SMS app folder (`%LOCALAPPDATA%\SocialMediaSalvager` on Windows, `~/Library/Application Support/SocialMediaSalvager` on a Mac) and the captures folder the person chooses. Do not install other software (no winget, choco, brew, pip or npm of your own), do not edit the installer, do not change system settings.
4. **Never handle the person's passwords or app codes.** The TickTick step runs in a terminal window of its own, where the person types their codes themselves. Do not ask for them in the chat.
5. **If the installer stops, stop too.** Show the person its message, which says what went wrong. Do not try to work around it. `social-media-salvager --diagnose` writes a report they can read and share.

## Step 1: check the machine

- Confirm you are in the SMS folder: it holds `install.ps1`, `install.sh` and this file.
- Windows 11 on an Intel or AMD processor is supported. A Mac with Apple silicon uses `install.sh`, which has not been tested yet: say so. Linux has no installer: say so and stop.
- Say in one or two lines what you found.

## Step 2: show the plan, then wait

Run the installer in plan mode. It checks what is already on the computer, prints every part with its download size and space on disk, and changes nothing:

```
powershell -ExecutionPolicy Bypass -File install.ps1 -Plan
```

On a Mac: `bash install.sh --plan`.

Show the person the whole table as it printed, with the total, the folder it goes into, and the line on how to remove it later. Tools already on the computer are marked "found, skipping". Then ask: **"Download and install? (yes / no)"**, and wait for the answer.

If they already have the faster-whisper `small` speech model in a folder of their own, add `-Model "<that folder>"` (Mac: `--model "<that folder>"`) to both commands.

## Step 3: install, after the yes

Only after a clear yes:

```
powershell -ExecutionPolicy Bypass -File install.ps1 -Yes
```

On a Mac: `bash install.sh --yes`.

It takes a while: about 15 to 20 minutes on a fresh computer, mostly downloads. Tell the person that before you start. `-Yes` takes the default answers to the setup questions; you ask them properly in step 4.

## Step 4: the setup questions, in the chat

Ask these one at a time, with the suggestion in brackets:

1. **Where should your captures land?** [`Social Media Salvager` in their home folder.] To share from a phone through files, it must be a folder that syncs: iCloud Drive, Google Drive, OneDrive or Dropbox.
2. **Who goes through the captures with you?** [a session] A chat or coding session they open when they want (Claude, ChatGPT, Claude Code, Codex, Antigravity), or their own always-on agent that watches a folder. For an agent, also ask which folder it watches.
3. **What should be kept beside the text?** [a few stills] A few stills from each video, the stills and the whole video file (much more space), or text only.
4. **Start checking by itself at sign-in?** [yes]
5. **How will you send posts from your phone?** [TickTick] Through TickTick, a free to-do app (recommended; about five minutes to set up), or by saving small text files into a synced folder.

Then record the first four in one go. Use the real folder paths, in quotes:

```
social-media-salvager --setup --captures "<folder>" --ending session --media frames --signin yes
```

For an agent: `--ending agent --handoff "<the folder it watches>"`. If the command is not found yet, open a new terminal, or run it as `"%LOCALAPPDATA%\SocialMediaSalvager\venv\Scripts\social-media-salvager.exe"` (Mac: `~/.local/bin/social-media-salvager`).

If they chose **TickTick**, open a terminal window of its own for them, because it asks for codes they type themselves:

```
Start-Process powershell -ArgumentList '-NoExit', '-Command', 'social-media-salvager --ticktick'
```

On a Mac: `open -a Terminal` and have them run `social-media-salvager --ticktick`. Tell them to follow the steps it prints and come back when it says Done. If they would rather do it later, that is fine: the links folder works meanwhile.

## Step 5: a first capture, together

Ask the person for a link to a post they saved recently, and one line on why. Then run:

```
social-media-salvager "<the link>" "<why they saved it>"
```

A video takes about as long as it plays. When it says `captured`, open the packet it names, in the `captures` folder, and show them the top part and the first section. If it failed, read them the reason it gives.

If they set up TickTick, ask them to share one post to their SMS inbox list from the phone, wait two minutes, run `social-media-salvager --run`, and check the task got ticked.

## Step 6: finish

Tell them, in a few lines:

- Their page: type `social-media-salvager`.
- How to save from the phone: [docs/PHONE.md](docs/PHONE.md).
- Their history: `history.html` in the captures folder.
- To decide on what is waiting: open a session in the captures folder and say "go through my captures" (see [docs/SESSION-SETUP.md](docs/SESSION-SETUP.md)), or use their agent.
- To remove everything: `social-media-salvager --uninstall`. It asks whether the captures stay.
