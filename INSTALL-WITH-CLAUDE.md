# Install SMS with your AI assistant

**For the person:** open Claude Code, Codex or another coding agent in this folder and say `install SMS`. It reads this file and walks you through. You stay in charge: nothing downloads until you say yes.

**For the assistant:** you are installing Social Media Salvager (SMS) for the person you are talking to. Follow the steps below in order. Talk to them in plain words, one step at a time.

## Rules you never break

1. **Never skip the yes.** Nothing is downloaded or installed until the person has seen the download and space list in step 2 and answered yes in their own words. A yes to something else, or a yes you assume, does not count. If they say no or hesitate, stop and say nothing was changed.
2. **Never ask for administrator rights.** No "Run as administrator", no `sudo`, no `-Verb RunAs`, no change to the execution policy beyond the one run below (`-ExecutionPolicy Bypass` applies to that one command only). SMS does not need them. If something seems to need them, stop and tell the person.
3. **Touch nothing outside two places:** the SMS app folder (`AppData\Local\SocialMediaSalvager` in their user folder on Windows, `~/Library/Application Support/SocialMediaSalvager` on a Mac) and the captures folder the person chooses. Do not install other software (no winget, choco, brew, pip or npm of your own), do not edit the installer, do not change system settings.
4. **Never handle the person's passwords or app codes.** The TickTick step runs in a terminal window of its own, where the person types their codes themselves. Do not ask for them in the chat.
5. **If the installer stops, stop too.** Show the person its message, which says what went wrong. Do not try to work around it. Once SMS is installed, `SMS --diagnose` (see step 3) writes a report they can read and share.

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

If Windows shows a warning about a file from the internet when the installer starts, the README's Install section says what to click.

## Step 3: install, after the yes

Only after a clear yes:

```
powershell -ExecutionPolicy Bypass -File install.ps1 -Yes -NoSetup
```

On a Mac: `bash install.sh --yes`.

It takes a while: about 15 to 20 minutes on a fresh computer, mostly downloads. Tell the person that before you start. `-NoSetup` installs only: nothing is set up and no captures folder is made until you have their answers in step 4.

### The SMS command, from here on

Your terminal started before SMS was installed, so it does not know the `social-media-salvager` command yet, and neither does any window you open from it. Use the full path every time, in this form, which works in PowerShell with spaces in the path:

```
& (Join-Path $env:LOCALAPPDATA SocialMediaSalvager\bin\social-media-salvager.exe) --status
```

The installer also prints this path on its last line. Below, `SMS` stands for that whole `& (Join-Path ...)` part. If your shell is bash rather than PowerShell, wrap each command in single quotes: `powershell -NoProfile -Command '& (Join-Path $env:LOCALAPPDATA SocialMediaSalvager\bin\social-media-salvager.exe) --status'`. On a Mac the command is `~/.local/bin/social-media-salvager`.

## Step 4: the setup questions, then start SMS

Ask these one at a time, with the suggestion in brackets:

1. **Where should your captures land?** [`Social Media Salvager` in their home folder.]
2. **Who goes through the captures with you?** [a session] A chat or coding session they open when they want (Claude, ChatGPT, Claude Code, Codex, Antigravity), or their own always-on agent that watches a folder. For an agent, also ask which folder it watches.
3. **What should be kept beside the text?** [a few stills] A few stills from each video, the stills and the whole video file (much more space), or text only.
4. **Start checking by itself at sign-in?** [yes]
5. **Do you want to send posts from your phone?** [yes] The phone route is TickTick, a free to-do app, with about five minutes of setup. Without it, they paste links into their SMS page on this computer.

Then record the first four in one go, with the real folder paths in quotes:

```
SMS --setup --captures "<folder>" --ending session --media frames --signin yes
```

For an agent: `--ending agent --handoff "<the folder it watches>"`. This makes the captures folder they chose, and no other.

Then start SMS and open its page:

```
SMS
```

The page opens in their browser, and SMS keeps checking for new posts from now on, also after the page is closed. Tell them that.

If they chose **TickTick**, open a terminal window of its own for them, because it asks for codes they type themselves:

```
Start-Process powershell -ArgumentList '-NoExit', '-Command', '& (Join-Path $env:LOCALAPPDATA SocialMediaSalvager\bin\social-media-salvager.exe) --ticktick'
```

On a Mac: `open -a Terminal` and have them run `~/.local/bin/social-media-salvager --ticktick`. Tell them to follow the steps it prints and come back when it says Done. If they would rather do it later, that is fine: they can paste links into their page meanwhile, and run `social-media-salvager --ticktick` when ready.

## Step 5: a first capture, together

Ask the person for a link to a public post they saved recently, and one line on why. Then run:

```
SMS "<the link>" "<why they saved it>"
```

SMS is running, so the capture goes into its queue and the page shows it going through. A video takes about as long as it plays. Check with `SMS --status` every minute or so until it is no longer capturing.

- **If it is captured,** go on to step 6.
- **If it failed,** `SMS --status` gives the reason. Read it to them in plain words and offer to try another public link.

If they set up TickTick, ask them to share one post to their SMS saves list from the phone, with a line on why in the description. Wait two or three minutes, then check `SMS --status` and the page: the post should be there, and the task ticked in TickTick. Do not use `--run` for this check, because it would hide an SMS that is not running.

## Step 6: the first verdict, together

This is what SMS is for, so do not skip it. Open `SESSION-INSTRUCTION.md` in their captures folder and follow its rules for this one capture: open the packet (the newest file in the `captures` folder, or the one `SMS --status` names), then go through it with them:

1. What it is, in two or three lines.
2. Is it real? What holds up, what does not, what you cannot tell.
3. Is it useful to them? Weigh it against why they saved it.
4. Ask for their verdict, **adopt, park or drop**, with your recommendation and the reason for it. Ask for what is missing: what it becomes and where for adopt, why and what brings it back for park, why for drop.

The verdict is theirs. Never choose for them and never record one they have not given. When they have given it, record it:

```
SMS --verdict <ID> adopt "why" --to "what it becomes and where it goes"
SMS --verdict <ID> park "why" --until "a date, a project or an event"
SMS --verdict <ID> drop "why"
```

Then show them that it is recorded: the page, or `history.html` in their captures folder, now shows it with its verdict.

- **If they do not want to decide yet,** record nothing. The capture stays waiting for them, on the page and in any later session.
- **If they chose their own always-on agent,** first agree who goes through this first capture: the two of you now, or their agent later. If it is the agent, stop here and leave the packet to it. Never write the agent's acknowledgment (`ack:`) yourself, and never record a verdict for the agent.

## Step 7: finish

Leave the SMS page open. Tell them, in a few lines:

- Their page: `social-media-salvager` in any new terminal. SMS keeps running in the background.
- How to share from the phone: [docs/PHONE.md](docs/PHONE.md).
- Their history: `history.html` in the captures folder.
- To decide on what is waiting next time: open a session in the captures folder and say "go through my captures" (see [docs/SESSION-SETUP.md](docs/SESSION-SETUP.md)), or use their agent.
- To remove everything: `social-media-salvager --uninstall`. It asks whether the captures stay.
