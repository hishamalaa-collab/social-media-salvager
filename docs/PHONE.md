# Share from your phone

Your phone adds a line to `inbox.md`. A sync service carries the file to your computer, and SMS picks the line up within about two minutes of it arriving. For this to work, choose a synced folder when setup asks where your captures land. To change it later, run `social-media-salvager --setup`.

Your computer has to be on and SMS running. If it is not, the lines simply wait in the file.

## iPhone: a Shortcut

> **Status: untested.** These steps have not been proven on a phone yet.

You need iCloud Drive on the phone, and on your computer too (on Windows: the iCloud app, with iCloud Drive switched on). Put your captures folder inside iCloud Drive.

1. Open **Shortcuts**, tap **+**, and name the shortcut `Salvage`.
2. Tap the **i** (details) and switch on **Show in Share Sheet**. Back in the shortcut, set what it receives to **URLs** and **Text** only.
3. Add the action **Get URLs from Input**, with **Shortcut Input** as the input.
4. Add **Get Item from List**: **First Item** from **URLs**.
5. Add **Ask for Input**: type **Text**, prompt `Why are you saving this?`
6. Add **Text**, and fill it with the item from step 4, a space, a bar, a space, then the answer from step 5: `Item from List | Provided Input`
7. Add **Append to Text File**. Append the **Text** from step 6, choose your captures folder in iCloud Drive, set the file path to `inbox.md`, and leave **Make New Line** on.
8. Add **Show Notification**: `Saved`.

To use it: in TikTok, Instagram, YouTube or Safari, tap **Share**, then **Salvage**, and type your note. If it is not in the list, scroll to the end and tap **Edit Actions**.

For a screenshot: tap **Share**, then **Save to Files**, and pick the `drop` folder inside your captures folder.

## Android: Markor and a sync app

> **Status: untested.** These steps have not been proven on a phone yet.

Android has no built-in way to add a line to a file, so this route uses two apps:

- **Markor**, a free text editor that can add shared text to a file.
- A two-way folder sync app for your cloud service, such as **Autosync for Google Drive**.

1. In the sync app, pair your captures folder in the cloud with a folder on the phone, for example `Documents/Salvager`. Choose **two-way** sync.
2. In Markor, open that folder and check that `inbox.md` is there.
3. In any app, tap **Share**, then **Markor**. Choose the option to add to an existing file and pick `inbox.md`.
4. To add a note, type ` | ` and your reason after the link, on the same line.

For a screenshot: share it to your cloud app and save it in the `drop` folder.

## Through your agent

If your always-on agent has a chat on your phone, share the link there and have the agent run this on your computer:

```
social-media-salvager "https://..." "why I saved this"
```

## Check that it works

Share one link, wait for the sync, then run `social-media-salvager --run` on the computer. If nothing is found, open `inbox.md` on the computer. If the line is not there, the sync has not delivered it yet.
