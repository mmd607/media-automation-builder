# Changing a design

Start with the recipe: style, colours, brand. Then edit `templates/` in the project. Changed templates are noticed and everything
is rendered again.

| File | Content |
|---|---|
| `base.css` | fonts, colours, type sizes, picture frame, the three styles |
| `parts.html` | top line, bottom line, points, picture |
| `poster.html`, `carousel.html`, `intro.html` | the layouts |
| `cinema.html`, `cinema.css`, `edit.html` | film posters and the edit; colours and grain are in `mediakit/film.py` |
| `runtime.js` | fitting, layout checks, moving a video to an exact time; rarely needs a change |

- Sizes use `--u`, one hundredth of the shorter side, so one rule works in every format. `.wide` and `.tall` are the two shapes.
- Titles use `--k`. `runtime.js` lowers it until the page fits. Keep the `max(...)` around small text: it is the smallest readable size.
- Put `data-text` on text that must stay inside the page and `data-block="name"` on parts that must not overlap. The checks only see
  elements that carry them.
- Animate with CSS only: `animation: name .6s ease calc(var(--start) + .3s) both`. Do not use timers, `requestAnimationFrame`,
  transitions or `<video>`: they follow the clock, and frames are not drawn in real time.
- To add a style, add its colours to `STYLES` in `mediakit/config.py` and its rules to `base.css`.
- To match a reference, first describe what makes it work (grid, type size and weight, spacing, colour areas, motion). Then compare
  your sample with it side by side.
- Fonts are in `fonts/` with their licence. Another font needs a licence that allows embedding; ask before downloading one.
