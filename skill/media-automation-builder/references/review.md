# Looking at the results

The program checks what can be measured: size, frame rate, length, complete decoding, black passages, almost empty pictures,
loudness, text outside its area, overlapping parts, too long captions, contrast of the chosen colours. It cannot see whether the
result is good. Open every sheet in `out/_sheets/`, and the first item at full size.

## Every image
- Is the title readable at the size of a phone feed (about 400 px wide)?
- Does the line break make sense? Shorten or reword if one small word stands alone.
- Is the picture legible? A chart with many small panels is not: crop one panel and enlarge its labels for a poster.
- Is anything important cropped, above all faces? Set `fit: whole`, or crop the picture first.
- Do number and label match the source exactly?
- Persian: right-to-left order, half-spaces, Persian digits, Latin words in the right place.
- Next to each other: do the items look like one series?

## Every video
- Look at the sheet, and extract a frame shortly after each scene change:
  `ffmpeg -ss 4.5 -i file.mp4 -frames:v 1 frame.png`
- Can each scene be read before it changes? Notes from the program about this are to be taken seriously.
- Do captions cover something?
- Sound: levels are measured, but you cannot hear it. Ask the user to listen to the sample before the batch.

Say which of these you did. "All checks passed" is not the same as "I looked at them".
