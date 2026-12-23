# How much to capture

Each capture has a depth. You do not have to choose: **standard** is the default. To choose, start your note with `brief` or `full`, or put `#brief` or `#full` anywhere in it. In TickTick, a tag `brief` or `full` works too. The depth word is taken out of the note.

| Depth | What SMS keeps | What the assistant does | Use it for |
|---|---|---|---|
| **standard** | The words: caption, transcript, text on screen, links. Four stills from a video | Covers the main points | Most things |
| **brief** | The words, without stills or text read off the screen | Keeps it to a few short lines | A quick "is this anything?" |
| **full** | Everything in standard, with twelve stills and twice the screen reading | Goes through every step, keeping numbers, names and settings | A tutorial you will follow step by step |

For example:

```
social-media-salvager "https://www.tiktok.com/@someone/video/123" "a new way to plan the week"
social-media-salvager "https://www.tiktok.com/@someone/video/123" "brief: is this tool real?"
social-media-salvager "https://www.youtube.com/watch?v=abc" "full: the setup steps for my own server"
```

The capture records the depth (`depth: full`), and the instructions tell your assistant what each one means.
