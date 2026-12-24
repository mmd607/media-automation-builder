# Design

Approved in conversation on 2026-12-25.

**Goal.** A skill for Claude Code and Codex. The user says which images or videos they need; the agent interviews them,
shows one sample, then produces the whole batch from a list, checks it, and hands over a folder that makes the next
batch with one command. First use: presenting projects on GitHub and LinkedIn, in English and Persian.

**Not goals.** Generative image or video models, paid or keyed APIs, character stories (other skills do that), editing
long recordings, posting to social platforms.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| The agent writes rendering code each time | Free-form, but slow and new bugs every time | no |
| **Tested templates driven by one recipe and one list** | The agent edits YAML, CSV and CSS; limited to what a template can show | **chosen** |
| Online media services | Photorealistic results, but keys, cost and data leaving the machine | no |

## Decisions

- One skill, not two: brief, list, brand, sizes, checks and hand-over are the same for images and video.
- Pages are HTML/CSS drawn by the Edge or Chrome that is already installed. A video is the same page, with every CSS
  animation paused and moved to the exact time of each frame, piped to FFmpeg. Output does not depend on machine speed.
- The renderer blocks network requests. Everything comes from the project folder.
- Text shrinks to a minimum size, then the render fails. It is never cut silently.
- Problems in the list are reported together, by item and column, before anything is rendered.
- Unchanged items are skipped, using a hash of the item, recipe, templates, engine and media files.
- Fonts: Vazirmatn (Persian and Latin) and JetBrains Mono, both OFL, copied with their licence.
- Voice is optional: a recording, or Piper with a voice file the user has. Piper is GPL and is run as a separate program.

## Layout

    skill/media-automation-builder/  the installable skill
      SKILL.md, references/          workflow and details
      scripts/                       check_env.py, new_project.py
      assets/template/               the project that is copied (engine, templates, fonts, tests)
      assets/recipes/                starting recipes and lists
    tests/                           tests of the skill itself
    examples/                        a real run
    install.py

## Failure modes the tests must cover

1. Text too long for the design; Persian and mixed-direction text.
2. Lists saved by Excel: BOM, semicolons, legacy encoding; duplicate ids, missing files, unknown columns.
3. Recipe typos: unknown keys are errors.
4. Wrong size, frame rate or duration, black or empty output, missing or silent audio.
5. A rerun must not redo unchanged items, and must redo changed ones, including a changed picture with the same name.
6. An interrupted or failed render must not leave a file that looks finished.
