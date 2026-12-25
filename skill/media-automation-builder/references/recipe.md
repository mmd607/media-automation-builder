# Recipe and list

## recipe.yaml

```yaml
name: my-media
language: en                 # default for items: en or fa (fa is laid out right to left)
items: items.csv             # .csv, or .yaml for long text
out: out
brand: {label: "ML PORTFOLIO", handle: "github.com/me", logo: null}
theme:
  style: night               # night: dark, fine grid | paper: light, strong rules | block: flat colour, black
  accent: null               # "#rrggbb" in quotes; also background and text. Contrast is checked
cinema:                      # for the templates cinema and edit, see cinematic.md
  look: onesheet
  grade: natural
  grain: 1.0
  title_font: null
outputs:
  - {template: poster, formats: [portrait, github]}
  - {template: intro, formats: [vertical]}
video:
  seconds: 20                # a wish: it gets longer when there is more to read or say, and a note says so
  fps: 30
  crf: 18                    # quality; lower is better and larger
  voice: none                # none | file | piper
  voice_model: null          # path of a Piper .onnx voice that is already on the machine
  captions: true             # burn captions in; an .srt is written either way
  music: null                # a file you may use; it is made quieter while somebody speaks
  music_db: -20              # music level under a voice
```
Unknown settings are errors. Several recipes can share a folder: `python -m mediakit render --recipe other.yaml`; give each its own `out`.

| Format | Pixels | Use |
|---|---|---|
| `square` | 1080 x 1080 | feeds |
| `portrait` | 1080 x 1350 | LinkedIn and Instagram posts, carousels |
| `vertical` | 1080 x 1920 | stories, Reels, Shorts |
| `landscape` | 1920 x 1080 | YouTube, slides |
| `github` | 1280 x 640 | repository social preview |
| `link` | 1200 x 627 | link previews |

## The list

One row per item. Only `id` and `title` are required. `*word*` highlights a word. `|` separates parts, `::` separates a heading
from its text. Save from Excel as "CSV UTF-8"; commas and semicolons both work.

| Column | Meaning |
|---|---|
| `id` | used in file names: letters, digits, `-`, `_` |
| `kicker` | small label: topic or series |
| `title`, `subtitle` | title up to about 8 words, subtitle one sentence |
| `points` | `Heading :: text \| Heading :: text`; a poster shows the first three, and only without a picture |
| `stat`, `stat_label` | one number and what it means; counts up in videos |
| `image`, `clip` | file path, relative to the recipe. Videos use the clip if both are given; its sound is not used |
| `fit` | `crop` or `whole`; empty decides by itself (charts and screenshots whole, photos cropped) |
| `cta` | closing line |
| `narration` | one part per scene, separated by `\|`; spoken by Piper, and shown as captions |
| `voice_file`, `captions_file` | own recording for the whole video, and its .srt |
| `language`, `accent` | override the recipe for this item |
| `look`, `grade`, `credits`, `focus`, `subject`, `place`, `shots` | templates `cinema` and `edit`: [cinematic.md](cinematic.md) |

Scenes of an `intro` video, in this order, each only if its field is filled: title, media (`image` or `clip`), points, stat, end (`cta`).
`check` names the scenes when the number of narration parts is wrong.

Caption times inside a scene are estimated from the length of the text. For exact times give a `captions_file`.

## Results

`out/<id>/<id>-<template>-<format>.png | .mp4 | .srt`, carousels as `-01.png` ... and `.pdf`. `out/manifest.json` records what was
made and which checks failed. Delete nothing by hand to force a new version: use `--force`.
