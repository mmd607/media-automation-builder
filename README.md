<p align="center"><img src="docs/banner.svg" width="100%" alt="Media Automation Builder"></p>

# Media Automation Builder: a skill for Claude Code and Codex

[![tests](https://github.com/mmd607/media-automation-builder/actions/workflows/tests.yml/badge.svg)](https://github.com/mmd607/media-automation-builder/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-007808?logo=ffmpeg&logoColor=white)
![Licence](https://img.shields.io/badge/licence-MIT-2f7a54)

[Install](#install) · [Without an agent](#without-an-agent) · [What was and was not tested](#what-was-and-was-not-tested) · [Limits](#limits)

Tell a coding agent which images or videos you need ("a poster and a short video for each of these ten projects"). With this
skill it asks what they are for, drafts the list from your files, shows one sample, and then makes the whole batch: posters,
cover images, carousels and short title videos in several sizes, in English or Persian. You keep a folder that makes the next batch
with one command.

![Cinematic posters from real photographs](docs/images/cinema.jpg)

**Cinematic posters and edits from real photographs.** Nothing here is generated: film colour, light, grain, printing inks and typography
are applied to photographs you own or that are in the public domain. A poster costs the agent one short row of text
(the eight above are 1,400 characters together), because the art direction is in the engine and not in the prompt.

![Frames of an edit](docs/images/edit-frames.jpg)

An edit is a list of photographs and clips, cut in a rhythm or on the beat of your music ([example, reduced in size](docs/images/edit-example.mp4)).
`python -m mediakit looks` shows one photograph in every look and grade on a single sheet:

![One photograph in all looks](docs/images/looks.jpg)

## Charts, numbers and explanations

Everything runs on your computer. No API keys, no paid services, no image-generation model: the designs are HTML and CSS,
drawn by the Edge or Chrome you already have, and FFmpeg writes the videos.

![Posters made from one list](docs/images/posters.jpg)

![Frames of one video](docs/images/intro-frames.jpg)

The poster and carousel images come from one real run: six rows of a CSV became 24 outputs ([a complete video](docs/images/intro-example.mp4)).

| Template | Result | Sizes |
|---|---|---|
| `cinema` | film-style poster from a photograph: five looks, six grades | square, portrait, vertical, landscape, GitHub preview, link preview |
| `edit` | cinematic video from 3-40 photographs and clips, 24 fps, optional music | the same |
| `poster` | one image per item, with a picture, a number or points | the same |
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
python skill/media-automation-builder/scripts/new_project.py --kind cinema --name my-media --out my-media
cd my-media && pip install -r requirements.txt
# edit recipe.yaml and items.csv (one row per item); other kinds: edit, poster, carousel, intro, both
python -m mediakit check     # all faults in recipe and list, by row
python -m mediakit looks     # cinema: one photograph in every look, on one sheet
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
| Tests | 88 pass on Windows 11, Python 3.13, Edge 159, FFmpeg 9 |
| Real run, charts and numbers | 6 items, 24 outputs (12 posters, 6 carousels, 6 videos of 25-26 s), all passed the checks. I looked at all posters and slides, and at sampled frames of every video, not at every frame. The first drafts had cut chart labels, touching text and lonely words; those were seen by looking, not by the checks |
| Real run, cinematic | 8 posters and one 16 s edit from 12 CC0 photographs, in a project created by the skill. All posters and sampled frames of the edit were looked at. The same rows were also rendered in square, vertical, landscape and GitHub size: 30 of 32 worked; `behind` was refused with a reason in the two wide sizes, where its subject leaves no room above |
| Cuts on the beat | tested with synthetic pulses at 84, 100 and 128 beats per minute, **not with real songs** |
| Speed | about 1 s per image and 13-22 s per 25 s vertical video (30 fps) on a laptop. Cinematic: 1-4 s per poster, about 1 min for a 16 s vertical edit |
| Voice, music, captions | tested with a Piper voice, test tones and an own caption file. Levels were measured; **nobody has listened to a result yet** |
| Caption timing with Piper | estimated from text length within each scene, not from the sound |
| Persian voice | not tested, no such voice was available |
| Claude Code | installed, and a running session listed the skill. **No complete run by a fresh session yet**: the real run was done by the session that wrote the skill |
| Codex | installed, and the skill format is valid. **Not run in Codex** |
| Linux, Chrome, Python 3.10 and 3.12 | CI passed for the first version; macOS is untested |
| Very large batches | not tested beyond 24 outputs |

## Limits

- A cinematic poster is as good as its photograph. The cut-out for the look `behind` needs a clear outline; hair or a busy background may fail. It refuses doubtful cases, sometimes also one that would have looked fine, and Persian titles rarely fit it.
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

MIT. The fonts Vazirmatn, JetBrains Mono, Jost, Instrument Sans, Literata and Beiruti are under the SIL Open Font License ([text](skill/media-automation-builder/assets/template/fonts/OFL.txt)).
Piper (GPL-3.0) is optional, not included, and run as a separate program; each voice file has its own licence, so check it before
publishing. The example photographs are CC0; sources are in [examples/cinema](examples/cinema/README.md). Design notes: [docs/design.md](docs/design.md).
