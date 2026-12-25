---
name: media-automation-builder
description: Build a repeatable automation that makes designed images or short videos from a list - cinematic film-style posters and beat-cut edits from real photographs, social and GitHub cover images, multi-slide carousels, and 10-60 second title-and-text intro videos with the user's own pictures or clips, captions and optional voice, in English or Persian. Use when the user wants a cinematic or movie-style poster, a video edit from photos or clips, many consistent images or videos, one design in several sizes, visuals for projects, products, events or posts from a CSV, or asks to automate making images or videos. Not for AI-generated photorealistic pictures or footage, cartoon or character story videos, editing long recordings, or posting to social platforms.
---

# Media automation builder

Turn a request such as "a poster and a 20-second video for each of these ten projects" into finished, checked files and a
folder that makes the next batch with one command. The engine and the designs exist and are tested: copy them with
`scripts/new_project.py`, then edit `recipe.yaml`, the list and, if needed, the CSS. Do not write a new renderer.
Talk to the user in their language. Paths below are relative to this skill's folder.

## Workflow

### 1. Find out what is needed
Read [references/interview.md](references/interview.md). Ask only what the request and the files leave open. If the content
already exists (READMEs, a table, a website export), read it and draft the list yourself instead of asking the user to type it.

### 2. Choose the output

| The user needs | Template | Notes |
|---|---|---|
| A film-like poster from a photograph | `cinema` | five looks, six film grades: [references/cinematic.md](references/cinematic.md) |
| An edit of photographs and clips, cut to music | `edit` | the same film look, 24 fps |
| One picture per item: post, cover, GitHub preview, story | `poster` | picture, or a big number, or up to three points |
| A swipeable explanation | `carousel` | one slide per point; also written as a PDF, which LinkedIn accepts |
| A short video per item | `intro` | title, picture or clip, points, number, closing line |

If the user wants something striking, emotional or "like a film", choose `cinema` or `edit`; for charts, numbers and explanations the others.
Sizes, fields and styles: [references/recipe.md](references/recipe.md). If none of these fits, say so. For one banner or a
character story another skill may be better.

### 3. Agree on the plan
In one short message: what will be made and how many files, sizes, style, language, where the words and pictures come from,
sound, and what this cannot do. Then create the project:
```bash
python <skill>/scripts/check_env.py
python <skill>/scripts/new_project.py --kind <cinema|edit|poster|carousel|intro|both> --name <name> --out <folder>
```
If Python packages are missing, use a virtual environment in the project. Nothing else is downloaded: the browser is the Edge
or Chrome already installed, and FFmpeg must be on PATH (videos only). Ask before installing or downloading anything.

### 4. Show one sample first
Fill in `recipe.yaml` and `items.csv`, then:
```bash
python -m mediakit check      # every fault in the recipe and list at once
python -m mediakit looks      # cinema only: one photograph in every look and grade on one sheet
python -m mediakit sample     # the first item only (--only <id> for another; choose the hardest one)
python -m mediakit sheet      # out/_sheets/*.jpg: open these and look
```
**Open the files and look at them yourself** before showing them: [references/review.md](references/review.md). Then show the
sample and wait for a yes. Changing the design after 100 renders is waste.

### 5. Make the batch
```bash
python -m mediakit render     # unchanged items are skipped, one failure does not stop the others
python -m mediakit sheet
```
Run long batches in the background: about 1 s per image and roughly 1 s per second of video. Look at every sheet. If text does
not fit, shorten the text; do not lower the limits. Fix the list or the design, then run `render` again.

### 6. Hand over
Tell the user where the files are, how many were made and looked at, which failed or carry a note, what you did not check
(for example that you cannot hear the sound), and how to repeat it: edit `items.csv`, run `python -m mediakit render`.

## Rules

- **Only true content.** Numbers, quotes and claims come from the user or their files. Never invent one to fill a slide.
- **Rights.** Use pictures, clips, music, voices and logos that the user owns or may use. Ask when it is unclear. A picture found
  online is not free to use.
- **Real people.** Do not alter a real person's face, body or words, clone a voice, or make it look as if they said or endorsed
  something. Ask whether people in private photos agreed to be shown.
- **No paid or keyed services** unless the user explicitly asks for one. The renderer itself has no network access.
- **The user publishes.** Do not post, schedule or bulk-upload anything.
- **The user's files stay as they are.** Copy media into `assets/`; never edit or delete the originals.
- To change a design, edit `templates/` in the project, not this skill: [references/design.md](references/design.md).
