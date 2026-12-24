# Media Automation Builder: a skill for Claude Code and Codex

Tell a coding agent which images or videos you need ("a poster and a short video for each of these ten projects"). With this
skill it asks what they are for, drafts the list from your files, shows one sample, and then makes the whole batch: posters,
cover images, carousels and short title videos in several sizes, in English or Persian. You keep a folder that makes the next batch
with one command.

Everything runs on your computer. No API keys, no paid services, no image-generation model: the designs are HTML and CSS,
drawn by the Edge or Chrome you already have, and FFmpeg writes the videos.

![Posters made from one list](docs/images/posters.jpg)

![Frames of one video](docs/images/intro-frames.jpg)

These come from one real run: six rows of a CSV became 24 outputs ([a complete video](docs/images/intro-example.mp4)).

| Template | Result | Sizes |
|---|---|---|
| `poster` | one image per item, with a picture, a number or points | square, portrait, vertical, landscape, GitHub preview, link preview |
| `carousel` | one slide per point, plus a PDF | the same |
| `intro` | video with animated text, your picture or clip, a counting number; optional voice, music and captions | the same |

Three styles come with it (`night` above, `paper` and `block` below). Colours, logo and CSS can be changed.

![The styles paper and block](docs/images/styles.jpg)

## Install

```bash
git clone https://github.com/mmd607/media-automation-builder.git
cd media-automation-builder
python install.py                    # Claude Code (~/.claude/skills) and Codex (~/.codex/skills)
python install.py --target codex     # only one of them
python install.py --project my-repo  # into one repository
```

Needs Python 3.10+, Edge or Chrome, and FFmpeg for videos. Start a new session and say what you want. To call the skill by name:
`/media-automation-builder` in Claude Code, `$media-automation-builder` in Codex.

## Without an agent

```bash
python skill/media-automation-builder/scripts/new_project.py --kind both --name my-media --out my-media
cd my-media && pip install -r requirements.txt
# edit recipe.yaml (style, sizes, length) and items.csv (one row per item)
python -m mediakit check     # all faults in recipe and list, by row
python -m mediakit sample    # the first item only
python -m mediakit render    # everything that is new or changed
python -m mediakit sheet     # contact sheets, to look at the results
```

## What it takes care of

- **Text always fits, or the item fails.** Titles shrink to a readable minimum. Text is never cut silently, and parts may not touch.
- **Persian is laid out properly:** right to left, joined letters, Persian digits, mixed with Latin words.
- **Videos do not depend on the speed of the computer.** Every frame is drawn at its exact time, then encoded.
- **Enough time to read.** A scene lasts as long as its text needs. If that breaks the wished length, a note says so.
- **Finished files are measured:** size, frame rate, length, complete decoding, black passages, flat images, loudness.
- **Reruns are cheap.** Only changed items are made again; a picture replaced under the same name counts as a change.
- **Lists from Excel work:** BOM, semicolons; a wrong encoding is explained instead of printed as rubbish.

## What was and was not tested

| | Status |
|---|---|
| Tests | 64 pass on Windows 11, Python 3.13, Edge 159, FFmpeg 9 |
| Real run | 6 items, 24 outputs (12 posters, 6 carousels, 6 videos of 25-26 s), all passed the checks. I looked at all posters and slides, and at sampled frames of every video, not at every frame. The first drafts had cut chart labels, touching text and lonely words; those were seen by looking, not by the checks |
| Speed | about 1 s per image and 13-22 s per 25 s vertical video (30 fps) on a laptop |
| Voice, music, captions | tested with a Piper voice, test tones and an own caption file. Levels were measured; **nobody has listened to a result yet** |
| Caption timing with Piper | estimated from text length within each scene, not from the sound |
| Persian voice | not tested, no such voice was available |
| Claude Code | installed, and a running session listed the skill. **No complete run by a fresh session yet**: the real run was done by the session that wrote the skill |
| Codex | installed, and the skill format is valid. **Not run in Codex** |
| Linux, Chrome, Python 3.10 and 3.12 | the CI workflow is written but **has not run yet**; macOS is untested |
| Very large batches | not tested beyond 24 outputs |

## Limits

- It arranges your words, pictures and clips. It does not invent photorealistic images or footage.
- One video layout: title, picture or clip, points, number, closing line. The sound of a clip is not used.
- Charts with many small panels are unreadable on a poster; cut out one panel first, as the example does.
- The checks find technical faults. Whether a design is good still needs eyes.
- It does not post anything anywhere.

## Tests

```bash
python -m pytest -q tests                                                          # the skill
cd skill/media-automation-builder/assets/template && python -m pytest -q           # the engine, with real browser and FFmpeg runs
```

The Piper test only runs if `PIPER_VOICE` points to a voice file.

## Licence

MIT. The fonts Vazirmatn and JetBrains Mono are under the SIL Open Font License ([text](skill/media-automation-builder/assets/template/fonts/OFL.txt)).
Piper (GPL-3.0) is optional, not included, and run as a separate program; each voice file has its own licence, so check it before
publishing. Design notes: [docs/design.md](docs/design.md).
