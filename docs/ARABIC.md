# Arabic videos

Transcripts of spoken Arabic dialect, Egyptian for example, are rough with the default speech model, `small`: you get the gist, but some words come out wrong. If you mainly save Arabic, switch to the larger `medium` model. It is a 1.5 GB download, takes 1.5 GB on disk, and transcribes more slowly:

```
social-media-salvager --speech-model medium
```

To go back, run `social-media-salvager --speech-model small`. Text on screen and in screenshots is read separately, and is not affected.
