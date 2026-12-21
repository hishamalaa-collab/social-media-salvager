# Share from your phone

There are two routes. **TickTick is the one to use**: it is a free to-do app with a share button on iPhone and Android, it tells you each save went through, and it keeps a ticked task for every capture as your history. The links folder is the simpler option, for people who do not want another app.

Either way, your computer has to be on and SMS running to capture. If it is not, what you shared simply waits.

## TickTick (recommended)

> **Status: being tested.** The steps below are checked on real phones before release; until then, treat them as a guide.

### Once, on your computer (about five minutes)

1. Install TickTick on your phone and make a free account, if you have none.
2. On your computer run:

   ```
   social-media-salvager --ticktick
   ```

3. Follow the steps it prints. In short: on TickTick's developer site you register a small app of your own called SMS, paste one address into it, and copy two codes back. Then you sign in to TickTick in your browser and click **Allow**. Nothing of anyone else's is used.
4. Pick the list SMS reads. A new list called **SMS inbox** is the default; use it only for posts you want to save.

SMS now checks that list every two minutes while it runs. Your sign-in stays on your computer, in the SMS app folder, never in your captures folder. TickTick sign-ins last about six months; when one runs out, SMS says so on `--status` and the fix is to run `--ticktick` again.

### Each time, on your phone

1. In TikTok, Instagram, YouTube, X, LinkedIn or your browser, tap **Share**, then **TickTick**. (On iPhone, if TickTick is not in the row, scroll to the end, tap **More** or **Edit Actions**, and switch it on.)
2. Pick the **SMS inbox** list.
3. In the task's description, write why you saved it. That note is what the capture is weighed against later.
4. Save.

Within about two minutes of your computer seeing it, SMS captures the post and ticks the task. A capture that fails keeps its task open, so you see it; the reason is on your page.

To ask for more or less, start the description with `brief` or `full`, or add a tag `full` or `brief`. See [How much to capture](../README.md#how-much-to-capture).

## The links folder (the simpler option)

You need a folder that syncs between your phone and your computer: iCloud Drive, Google Drive, OneDrive or Dropbox. Choose it when setup asks where your captures land (`social-media-salvager --setup` to change it). Inside it, SMS makes a folder called `links`.

Each save is one small new text file in `links`, with the link and your note in it. SMS only reads these files and never changes them, so your phone and your computer never write the same file at once, and nothing is lost to a sync clash. Any name works; the date and time is a good one.

### iPhone: a Shortcut

> **Status: being tested.**

1. Open **Shortcuts**, tap **+**, and name the shortcut `Salvage`.
2. Tap the **i** (details) and switch on **Show in Share Sheet**. Set what it receives to **URLs** and **Text** only.
3. Add **Ask for Input**: type **Text**, prompt `Why are you saving this?`
4. Add **Text**, and fill it with **Shortcut Input**, a new line, then **Provided Input**.
5. Add **Save File**. Turn off **Ask Where to Save**, choose the `links` folder inside your captures folder, and set the subpath to the **Current Date** (format it as `yyyy-MM-dd HHmmss`) followed by `.txt`.
6. Add **Show Notification**: `Saved`.

To use it: tap **Share**, then **Salvage**, and type your note.

### Android: Markor

> **Status: being tested.**

You need **Markor**, a free text editor, and a two-way folder sync app for your cloud service, such as **Autosync for Google Drive**, pairing your captures folder with a folder on the phone.

1. In any app, tap **Share**, then **Markor**.
2. Choose to make a **new file** in the `links` folder.
3. Type your note on the line under the link, and save.

### The older inbox.md

`inbox.md`, one link per line with the note after a bar (`https://... | why`), still works. SMS only reads it too. If two devices add lines at the same moment, some sync services keep both versions as two files; the links folder avoids that.

## Screenshots

Save the picture into the `drop` folder inside your captures folder. To add a note, save a text file with the same name beside it (`talk.png` and `talk.txt`).

## Through your agent

If your always-on agent has a chat on your phone, share the link there and have the agent run this on your computer:

```
social-media-salvager "https://..." "why I saved this"
```

## Check that it works

Share one link, wait for it to reach your computer, then run `social-media-salvager --run`. If nothing is found, run `social-media-salvager --status`: it names a TickTick problem if there is one. For the links folder, check the file has arrived on your computer.
