# Set up a session

Your page has the line to paste for Claude Code or Codex, and the file for a chat. This page has the detail.

Choose the assistant you already use. Every route uses the same runbook, `SESSION-INSTRUCTION.md`, which setup puts in your captures folder. The session checks each capture online first, gives you a list, goes through up to ten with you, and makes something useful from what you adopt in an `adopted` folder beside your captures. The decision is always yours.

## Assistants that open folders

These read the captures and write your decision straight into them.

**Claude Code**

1. Open a terminal in your captures folder and type `claude`.
2. Say: `Let's go through my captures.` The `CLAUDE.md` in the folder points it to the runbook.

If you use the line from your page and Claude Code opens but does not answer, say the sentence again yourself. A new installation can restart itself once and drop the first message.

**Codex**

1. Open a terminal in your captures folder and type `codex`.
2. Say: `Let's go through my captures.` The `AGENTS.md` in the folder points it to the runbook.

**Antigravity**

1. Open your captures folder as the workspace.
2. Say: `Read SESSION-INSTRUCTION.md and follow it.`

Keep the normal permission prompts on in all three. The session reads this folder, edits the captures in it, writes what it makes into `adopted`, and reads public pages to check claims.

## Chats that cannot open folders

**Claude or ChatGPT, in the browser or the app**

1. On your page, choose **A chat app** and click **Make the file** (or run `social-media-salvager --review`). It writes `review.md`: the runbook and the ten oldest waiting captures, in one file. It says how many more wait.
2. Start a new chat, add `review.md`, and say: `Follow the instruction in this file.`
3. At the end the chat gives you one line per decision. Copy them.
4. Open your page (`social-media-salvager`), open **Paste decisions from a chat**, paste, and click **Record them**.

Adding the file sends the text of those captures to the company behind that chat. Pictures are not included.

To skip adding the runbook each time, make a Claude Project or a ChatGPT project and put the text of `SESSION-INSTRUCTION.md` in its instructions.

## No assistant at all

Open your page. Each capture has **Read the capture** and five boxes: adopt, adopt with a fix, adopt as reference, park or drop. One tap records it.

## An always-on agent

Point it at `AGENT-INSTRUCTION.md` in your captures folder, or paste that file into its instructions. It works the same way and writes your decision into the capture; SMS picks it up by itself.
