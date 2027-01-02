---
name: slides-design
description: Plan and build plain, visual-first slide decks as editable LibreOffice Impress (.odp) files - white background, no eyebrow labels, large text, and diagrams and screenshot/image placeholders on most slides. Use when asked to create, restyle or outline slides, a slide deck, a presentation, an Impress or .odp file, or slides for a tutorial or video.
---

# Slides design

The user edits these decks by hand afterwards. Give them a plain, roomy starting point that is
easy to change, not a finished design.

## Rules

- **White background** on every slide, title slides included. Near-black text. No theme, no
  gradients, no decoration.
- **No eyebrows.** Nothing sits above the title: no "Episode 1 of 11", section names, kickers or
  category labels. If the information matters, put it in the title or the speaker notes.
- **Show it.** At least two of every three content slides carry a diagram, screenshot or image.
  A row of text cards is not a visual. Before writing bullets, ask what the viewer would look at:
  - something on a screen → screenshot placeholder
  - how parts connect, a sequence or a loop → diagram
  - a real object, person or result → image placeholder
  - exact words to type → code box
- **Placeholders say what to capture.** Write "GitHub Settings → Pages, source set to main", not
  "screenshot". Use `SCREENSHOT:` or `IMAGE:` so they are easy to find.
- **Few words.** One idea per slide, about 15 words outside code. Explanations go in the notes.
- **Title says the point** ("Same input, new result"), in sentence case.

## Build a deck

1. Write the outline first: one line per slide with its title and its visual.
2. Put the deck in a JSON spec (format at the top of `scripts/build_deck.py`). Keep the spec in
   the scratchpad unless the user wants it in the project.
3. Run, don't read, the builder (needs LibreOffice and its Python `uno` module):

   ```bash
   python3 scripts/build_deck.py spec.json out.odp --preview preview_dir
   ```

4. Read every preview PNG. Fix clipped, overflowing or crowded text in the spec and rebuild.
5. Fix any warning about too few visuals.

For video with a webcam overlay, set `"keep_clear": [512, 316]` so the bottom right stays empty.

## Never overwrite the user's work

The user may have edited or opened a deck you generated. The builder refuses to replace an
existing or open file. Check `git status` or the file time first; pass `--force` only when the
file is unchanged since you made it. Otherwise write to a new name and say so.
