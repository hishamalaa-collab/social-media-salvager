# Set up the decider session

Choose the assistant you already use. Every route uses the same instruction, `SESSION-INSTRUCTION.md`, which setup puts in your captures folder.

## Assistants that open folders

These read the packets and write your verdict straight into them.

**Claude Code**

1. Open a terminal in your captures folder and type `claude`.
2. Say: `Let's go through my captures.` The `CLAUDE.md` in the folder points it to the instruction.

**Codex**

1. Open a terminal in your captures folder and type `codex`.
2. Say: `Let's go through my captures.` The `AGENTS.md` in the folder points it to the instruction.

**Antigravity**

1. Open your captures folder as the workspace.
2. Say: `Read SESSION-INSTRUCTION.md and follow it.`

Keep the normal permission prompts on in all three. The session only needs to read this folder and edit the packets in it.

## Chats that cannot open folders

**Claude or ChatGPT, in the browser or the app**

1. Run `social-media-salvager --review`. It writes `review.md`: the instruction and every waiting capture, in one file.
2. Start a new chat, add `review.md`, and say: `Follow the instruction in this file.`
3. At the end the chat gives you one line per verdict. Copy them.
4. Open your page (`social-media-salvager`), choose **Paste verdicts from a chat**, paste, and click **Record them**.

Adding the file sends the text of those captures to the company behind that chat. Pictures are not included.

To skip pasting the instruction each time, make a Claude Project or a ChatGPT project and put the text of `SESSION-INSTRUCTION.md` in its instructions.

## No assistant at all

Open your page. The next capture is at the top, and you can read it and record the verdict there.
