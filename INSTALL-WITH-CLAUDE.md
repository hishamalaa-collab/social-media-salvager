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
2. **What should be kept beside the text?** [a few stills] A few stills from each video, the stills and the whole video file (much more space), or text only.
3. **Start checking by itself at sign-in?** [yes]
4. **Do you want to send posts from your phone?** [yes] The phone route is TickTick, a free to-do app, with about five minutes of setup. Without it, they paste links into their SMS page on this computer.

Do not ask who will go through the captures: every capture can be read, taken to any AI session or handed to an agent, and nothing is chosen now.

Then record the first three in one go, with the real folder path in quotes:

```
SMS --setup --captures "<folder>" --media frames --signin yes
```

This makes the captures folder they chose, and no other, with both runbooks in it.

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

- **If it is captured,** go on to step 6. SMS ends a capture with one line, such as `1 in, 1 filed, 0 failed`, and how many wait to be decided.
- **If it failed,** `SMS --status` gives the reason. Read it to them in plain words and offer to try another public link.

If they set up TickTick, ask them to share one post to their SMS saves list from the phone, with a line on why in the description. Wait two or three minutes, then check `SMS --status` and the page: the post should be there, and the task ticked in TickTick. Do not use `--run` for this check, because it would hide an SMS that is not running.

## Step 6: show them the result

Open the capture for them: their page shows it under "Waiting to be decided", with **Read the capture**, and `history.html` in their captures folder links to the same readable page. Point out what SMS got (the caption, what was said, the words on screen, the links and the stills) and anything it names as missing.

Then name the three ways to use a capture, and stop:

1. **Read it**, on the page or in `history.html`. It opens with SMS closed.
2. **Take it to any AI session:** open Claude Code, Codex or another assistant in the captures folder and say "Let's go through my captures". For a chat that cannot open folders, `social-media-salvager --review` writes `review.md` to add to it.
3. **Hand it to an always-on agent:** point it at `AGENT-INSTRUCTION.md` in the captures folder.

Do not ask for a decision and do not record one. If they want to decide now, the five boxes on the page do it in one tap: adopt, adopt with a fix, adopt as reference, park or drop.

## Step 7: finish

Leave the SMS page open. Tell them, in a few lines:

- Their page: `social-media-salvager` in any new terminal. SMS keeps running in the background.
- How to share from the phone: [docs/PHONE.md](docs/PHONE.md).
- Their history: `history.html` in the captures folder.
- To go through what is waiting: open a session in the captures folder and say "Let's go through my captures" (see [docs/SESSION-SETUP.md](docs/SESSION-SETUP.md)), or use their agent.
- To check by hand instead of in the background: `social-media-salvager --run`.
- To remove everything: `social-media-salvager --uninstall`. It asks whether the captures stay.
