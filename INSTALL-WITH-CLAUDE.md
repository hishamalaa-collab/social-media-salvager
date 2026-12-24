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

- Confirm you are in the SMS folder: it holds `install.ps1`, `install.sh` and this file. Windows can unzip it into a folder inside another one of the same name; use the one that shows `install.ps1`.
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

On a Mac: `bash install.sh --yes --no-setup`.

It takes a while: about 15 to 20 minutes on a fresh computer, mostly downloads. Tell the person that before you start. `-NoSetup` (Mac: `--no-setup`) installs only: nothing is set up and no captures folder is made until you have their answers in step 4.

### The SMS command, from here on

Your terminal started before SMS was installed, so it does not know the `social-media-salvager` command yet, and neither does any window you open from it. Use the full path every time, in this form, which works in PowerShell with spaces in the path:

```
& (Join-Path $env:LOCALAPPDATA SocialMediaSalvager\bin\social-media-salvager.exe) --status
```

The installer also prints this path on its last line. Below, `SMS` stands for that whole `& (Join-Path ...)` part. If your shell is bash rather than PowerShell, wrap each command in single quotes: `powershell -NoProfile -Command '& (Join-Path $env:LOCALAPPDATA SocialMediaSalvager\bin\social-media-salvager.exe) --status'`. On a Mac the command is `~/.local/bin/social-media-salvager`.

## Step 4: four questions

Ask these one at a time, each marked with its number, with the suggestion in brackets:

1. **"1 of 4. How will you mostly use your captures?"** Under it: "This only sets what SMS shows you first. You can switch any time."
   - Read them myself
   - Go through them with an AI (Claude, ChatGPT or another) [suggested]
   - Hand them to my always-on agent
2. **"2 of 4. Where should your captures land?"** [`Social Media Salvager` in their home folder]
3. **"3 of 4. Do you want to send posts from your phone?"** [yes] It goes through TickTick, a free to-do app, and takes about 10 to 15 minutes, once. Without it, they paste links into their page on this computer.
4. **"4 of 4. Start checking by itself when you sign in?"** [yes]

Ask nothing else. Then record the answers in one go, with the real folder path in quotes. `--use` is `read`, `ai` or `agent`:

```
SMS --setup --use ai --captures "<folder>" --signin yes
```

This makes the captures folder they chose, and no other.

### If they said yes to the phone

Open a terminal window of its own for them, because it asks for codes they type themselves:

```
Start-Process powershell -ArgumentList '-NoExit', '-Command', '& (Join-Path $env:LOCALAPPDATA SocialMediaSalvager\bin\social-media-salvager.exe) --ticktick'
```

On a Mac: `open -a Terminal` and have them run `~/.local/bin/social-media-salvager --ticktick`.

Say this, and wait: "A new window is open. It shows one step at a time. Use the same TickTick account as on your phone. Tell me when it says Connected." If they would rather do it later, that is fine: they can run `social-media-salvager --ticktick` when ready, and paste links meanwhile.

### Then start SMS

```
SMS
```

Their page opens in the browser with one thing on it: how to send the first post. SMS keeps checking from now on, also after the page is closed.

## Step 5: the first capture, together

- **With TickTick connected:** the first capture is the post they share from the phone. Say: "On your phone, share one post to SMS saves, with a line on why." Do not ask for a link as well.
- **Without TickTick:** say: "Paste one link into your page, with a line on why."

Then check with `SMS --status` every minute or so. A post from the phone takes two or three minutes to arrive, and a video takes about as long as it plays. Do not use `--run` for this check, because it would hide an SMS that is not running.

If it failed, `SMS --status` gives the reason. Read it to them in plain words and offer to try another public post.

## Step 6: finish

When it is captured, say three things and stop:

1. **What was captured:** its title and what SMS got (the words, the text on screen, the links, the stills), and anything it names as missing.
2. **The one next step for the use they chose.** It is at the top of their page:
   - read: "On your page, click **Read the capture**."
   - ai: "On your page, copy the one line it shows and paste it into PowerShell." For a chat app: "On your page, choose **A chat app** and follow the three steps."
   - agent: "On your page, copy the one line it shows and paste it into your agent's instructions."
3. **"To open your page again, type `social-media-salvager`."** It works in any new terminal.

Do not ask for a decision and do not record one. Do not list the other ways, the files or more commands: they are in the README, if the person asks.
