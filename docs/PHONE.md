# Share from your phone

The phone route is **TickTick**, a free to-do app with a share button on iPhone and Android. It tells you each save went through, and it keeps a ticked task for every capture as your history.

Your computer has to be on and SMS running to capture. If it is not, what you shared simply waits in TickTick.

> **Status: being tested.** The iPhone steps are being checked. The Android steps have not been tested.

## Once, on your computer (about 10 to 15 minutes)

1. Install TickTick on your phone and make a free account, if you have none. Use that same account on the computer.
2. On your computer run:

   ```
   social-media-salvager --ticktick
   ```

3. Follow the steps. It shows one at a time. In short: on TickTick's developer site you register a small app of your own called SMS, paste one address into it, and copy two codes back. Then you sign in to TickTick in your browser and click **Allow**. Nothing of anyone else's is used.
4. Pick the list SMS reads. **SMS saves**, a new list, is the default; use it only for posts you want to save.

SMS now checks that list every two minutes while it runs. Your sign-in stays on your computer, in the SMS app folder, never in your captures folder. TickTick sign-ins last about six months; when one runs out, SMS says so on `--status` and the fix is to run `--ticktick` again.

## Each time, on your phone

1. In TikTok, Instagram, YouTube, X, LinkedIn or your browser, tap **Share**, then **TickTick**. (On iPhone, if TickTick is not in the row, scroll to the end, tap **More** or **Edit Actions**, and switch it on.) TikTok and some other apps open their own share panel first: tap **Other** (or **More**) there to reach the phone's share sheet, then **TickTick**.
2. Pick the **SMS saves** list.
3. In the task's description, write why you saved it. That note is what the capture is weighed against later.
4. Save.

Within about two minutes of your computer seeing it, SMS captures the post and ticks the task. A capture that fails keeps its task open, so you see it; the reason is on your page.

To ask for more or less, start the description with `brief` or `full`, or add a tag `full` or `brief`. See [How much to capture](DEPTHS.md).

## Without TickTick

Paste the link into your SMS page on your computer (`social-media-salvager`), with a line on why you saved it.

If your always-on agent has a chat on your phone, you can also share the link there and have the agent run this on your computer:

```
social-media-salvager "https://..." "why I saved this"
```

## Screenshots

On your computer, save the picture into the `drop` folder inside your captures folder. To add a note, save a text file with the same name beside it (`talk.png` and `talk.txt`).

## Check that it works

Share one link to SMS saves, then on your computer run `social-media-salvager --run`. If nothing is found, run `social-media-salvager --status`: it names a TickTick problem if there is one.
