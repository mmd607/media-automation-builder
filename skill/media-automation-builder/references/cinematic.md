# Cinematic posters and edits

Use `cinema` (posters) and `edit` (videos) when the user wants something like a film poster, a title sequence or a social "edit".
The engine does the art direction: film colour, glow at the edges of light, grain, a calm place for the title, printing inks taken from
the photograph. You choose the photograph, the look and the words. **Do not write new HTML or CSS for this**; one row per poster is enough.

## The photograph decides
A strong photograph with one clear subject and some empty space makes the poster. No setting rescues a weak one.
- First choice: the user's own photographs, at least 1080 px on the short side. Ask for them.
- Otherwise public-domain or CC0 archives. Ask before downloading, name the source and licence, and credit it.
- This skill does not generate pictures. If the user brings generated ones, choose those without plastic skin, symmetrical neon light or
  unreadable lettering, and say that they are generated when that matters.

## Work with few tokens
1. Write the rows. A poster is about five short fields.
2. `python -m mediakit looks --only <id>` puts one photograph in every look and grade on **one** sheet. Look at it once, choose.
3. `python -m mediakit sample`, look, then `render`. Judge the batch on the contact sheets, not file by file.
4. Change words and fields, not code. Do not read the templates unless a layout has to change.

## Looks

| `look` | What it is | Good for |
|---|---|---|
| `onesheet` | photograph to the edges, condensed title in its calmest part | most subjects |
| `behind` | large title partly hidden by the subject; needs `subject` | a clear outline against sky, water or a plain wall |
| `quiet` | small photograph on tinted paper, book serif | art-house, exhibitions, small or old photographs |
| `ink` | two-colour screen print with dots | bold shapes, music, low-resolution photographs |
| `still` | a film frame with a line under it like a subtitle | a sentence as title; people seen from far away |

| `grade` | Mood |
|---|---|
| `natural` | daylight negative |
| `dusk` | cool shadows, warm light |
| `tungsten` | warm, evening interiors |
| `faded` | old print, low contrast |
| `bleach` | hard, almost colourless |
| `silver` | black and white |

One grade per series. `cinema.grain` 0.6 to 1.4 is the useful range.

## Fields
- `title`: one to four words. ` / ` forces a line break. `subtitle`: one plain sentence.
- `credits`: `Role :: Name | Role :: Name`. Only true credits. A made-up film crew is a lie, not decoration.
- `focus`: `x y` in percent, the point that must stay in the frame. Empty finds it by itself.
- `subject` for `behind`: `left top right bottom` in percent **of the finished picture**; leave clear background above the subject.
  Include all of the subject, up to its highest point. The box fits one format; a wide picture is cut differently and needs its own row.
  Persian titles rarely work here: joined letters become unreadable sooner. The engine refuses a title when a whole letter is hidden.
- `place`: `top` or `bottom` for the title of `onesheet`; empty chooses the calmer side.
- `shots` for `edit`: 3 to 40 photographs or clips, `a.jpg | b.mp4 | c.jpg @ 70 40` (`@ x y` is the focus). The third is the title shot, the
  last one is held. `points` are lines over the montage, two or three at most. `cta` and `credits` make the closing card.
- `cinema.title_font`: the user's own font file. Check that its licence allows the use.

## The edit
24 frames per second, 12 to 25 seconds, 8 to 14 shots. With `video.music` the cuts fall on the beat; without a clear beat a note says so.
Cuts are hard, with one light leak after the title. Order the shots so that neighbours differ in size (wide, close) or direction. Clips keep
their own movement; their sound is not used. You cannot hear the music: ask the user to judge the timing.

## Why it does not look generated
Keep it that way when you change something:
- One idea and one title face per poster. Large differences in size, few elements, real empty space.
- Colours from the photograph. No neon, no glow around letters, no gradients on letters, no glass boxes, no round cards, no icons.
- Words a person would say: concrete, short. Not "unleash", "elevate", "a journey through", "where X meets Y"; no title made of three
  abstract nouns; no exclamation marks.
- Faces and bodies stay as they were photographed.

## Look before showing
Is the title readable at phone size? Does it cover a face or the subject? Is the cut-out clean along the edge? Does the picture still look like
a photograph at full size, and is it sharp enough (`check` warns about small files)? In an edit: look at a sheet with two frames per second.
