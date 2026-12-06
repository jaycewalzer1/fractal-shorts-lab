> Background note. Where it names `PLAYBOOK.md`, `model/`, `plan/` or `specs/`, those were folded into `OPTIMAL.md` and `insights/INSIGHTS.md` or removed on 2026-12-06.

# What our viewers watch (read 2026-11-30)

Source: YouTube Studio > Analytics > Audience, read in the browser on 2026-11-30. The "What your audience watches" card covers the last 7 days and lists five videos; that is the whole list ("Videos" tab; the card's "Shorts" tab was not opened). Everything else on the tab is the last 28 days.

## Who is watching

- Monthly audience 56.2K. 98.4% are new viewers.
- Countries: United States 15.7%, Indonesia 7.6%, Philippines 5.2%, Brazil 5.1%, India 4.9%.
- Age: 25-34 is 36.1%, 35-44 is 31.0%. Female 57.7%.
- Devices: mobile 72.4%, TV 12.1%.
- Channels the audience also watches: Virtual Lab (3.1K subs), Piano Pixels (607), Pati (4.8K), FunnyFailAll (29.4K), PianoCoozz (26.9K).

## The five videos

None of the five is a fractal. Two are the same ball-eats-wall simulation, one is a stacking-rings simulation, two are things landing on piano keys. All are one idea shown from the first frame, a count or fill that the viewer can see finishing, and a sound for every event.

| # | Video (YouTube id) | Channel | Views | Length | What it is |
|---|---|---|---|---|---|
| 1 | 7NSBDxAcofI | Virtual Lab | 1.4M | 15.2 s | A wall of small hexagonal bricks in eye-shaped colour bands with a hole in the middle and one white ball. Every brick a ball touches breaks and becomes another ball (white, pink, blue, purple, cyan). Three balls at 1.5 s, the hole is a quarter of the width at 6 s, the whole screen is balls by 14.9 s. Made with Python, per its description. |
| 2 | ZEc5MbpiOrs | Pati | 714.0K | 60.0 s | A ring bounces inside a white circle on navy and grows on every bounce. When it fills the space it locks as a thick band and the next ring starts inside it. Two rings of each rainbow colour, about 4 s each, then at 57 s everything bursts into confetti squares. |
| 3 | JXC7h6kY-eQ | Virtual Lab | 582.4K | 15.2 s | The same ball-eats-wall mechanic as #1. The bands are wavy rounded squares in rainbow order from the centre and the balls take the colour of the band being eaten. |
| 4 | KkuJYgVAMNc | Piano Pixels | 148.1K | 15.0 s | Black-MIDI art. Lines of text (wrong "squares": 1 squared = 11 up to 50 squared = 5050 and back) drawn out of MIDI notes on the four walls of a tunnel, flying at the viewer and landing on piano keyboards at the top and bottom, which light where notes land. |
| 5 | 3IiIqbzwsFc | FunnyFailAll | 96.1K | 14.2 s | Starfield, a checkerboard floor in perspective, six lanes of coloured cartoon chess pieces hopping toward a piano keyboard and landing on keys in rhythm. A heap builds at the front and tumbles away at the end. |

## Recreations (built 2026-11-30, scheduled Dec 8-18)

Jayce asked for the five biggest recreated one to one. They are in `out/rec/`, rendered by `render/recreate/`: our own code, colours, sprites, text and sound. Nothing of the originals is in the files: no audio, no titles, no text, no frames. Where the original had content of its own (the wrong-squares text, the tune) ours is different (powers of two; a pentatonic line written for it).

| File | Recreates | Renderer | Notes |
|---|---|---|---|
| eat_galaxy.mp4 | #1 | eat.py galaxy | 12,100 bricks, 15.16 s, wall gone at 14.85 s. Balls speed up through the video to match the original's slow start and fast finish. |
| rings.mp4 | #2 | rings.py | 14 rings, 186 bounces, burst at 57.35 s, 60 s. |
| eat_rainbow.mp4 | #3 | eat.py rainbow | Same sim, rounded-square rainbow bands, balls take the band's colour. Wall gone at 14.71 s. |
| tunnel.mp4 | #4 | tunnel.py | 51 lines, 2^1 = 2 up to 2^26 = 67,108,864 and back, 15 s. |
| chess.mp4 | #5 | chess.py | 62 notes on six pitches, heap tumbles at 13.2 s, 14.2 s. Pieces are drawn from the chess glyphs in a system font (Arial Unicode). |
| eat_mandel.mp4 | none (ours) | eat.py mandel | The #1/#3 mechanic with the wall coloured by the Mandelbrot set's escape bands and the set itself as the starting hole. The one version that carries the channel's subject. |

**Scheduled.** Jayce watched them on 2026-11-30 and said to queue all six in the trial slots. The experiment slots were full to Dec 27, so they took the first six phone-song slots (nothing in Studio had to move; the 17 songs each moved back, the last to Dec 30). Ids and slots are in `plan/recreations.csv`:

| id | file | posts (PT) | title |
|---|---|---|---|
| rc01 | eat_galaxy | Dec 8, 18:30 | one ball vs 12,000 bricks |
| rc02 | rings | Dec 10, 18:30 | two rings of every color, then it pops |
| rc03 | eat_mandel | Dec 12, 21:00 | 8 balls break out of the Mandelbrot set |
| rc04 | chess | Dec 14, 12:30 | every chess piece lands on its own note |
| rc05 | tunnel | Dec 16, 12:30 | powers of 2 played on a piano |
| rc06 | eat_rainbow | Dec 18, 09:30 | every brick it breaks becomes another ball |

This is a standing exception to the rule that the zoom is the channel's motif (PLAYBOOK, formula arm section), not the end of it.

**Where they fall short of one to one.** The originals' chess pieces are shaded cartoon drawings and ours are flat glyph shapes with an outline. The MIDI tunnel's text is smaller on the wall than the original's and our keyboards are flat strips, not angled. The ring video's bounce path and timing are ours, matched to about 4 s a ring, not frame-matched. Sound is synthesized here and has not been compared by ear against the originals.

## What it suggests for the fractal channel

- A visible finish line. Every one of the five shows progress toward an end the viewer can see coming (wall gone, rings full, count reaches the top). A zoom has no finish line unless the title gives it one, which is what "N x in T seconds" does.
- A sound per event. Riser is one sound per video. These are hundreds of small sounds that speed up.
- 15 s is the common length (four of five), against our 9 s.
- eat_mandel is the cheapest test of whether this audience follows the mechanic onto a fractal picture.
