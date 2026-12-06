# RFF_Super (github.com/superfractal/RFF_Super), read 2026-12-06 at v3.2.3

Jayce pointed at this repo as something to use. What it is and what we can take.

## What it is
A Windows x64 fractal renderer (C++20, Vulkan, GMP), a fork of Merutilm's RFF-2.0, with a GUI, a shader stack and a video timeline that exports through FFmpeg. Licence: GPLv3.

## What we cannot do with it
- **Run it in a cloud session.** It needs Windows and a Vulkan GPU, and ships as `bin/RFF_Super.exe`. Our pipeline is `render/zoom.py` on Linux CPUs. On Jayce's own machine (if Windows with a GPU) it can render zooms by hand; that is a manual workflow, not something the weekly audit can drive.
- **Copy its code here.** This repo is MIT. GPLv3 code pasted in would put the whole repo under GPL. Techniques and settings are free to reimplement; source files are not.

## What is worth taking (as ideas, reimplemented in render/)
Ranked by how much each changes the first frame, which is what OPTIMAL.md section 2 needs:

1. **Lighting and relief** (slope / normal-map shading from the iteration field). Turns flat bands into an embossed surface. Biggest change in look per line of code; needs only the smooth iteration count we already compute.
2. **Stripe average colouring.** Adds fine striation inside bands; reads as a different texture at the same target.
3. **Orbit-trap and escape-angle colouring.** A different colour source than iteration count, so the same region gets a different structure, not just a different palette.
4. **Bloom and fog.** Cheap post-process on frames; changes mood (neon glow, depth haze).
5. **Palette offset animation and band lines.** Small; useful as within-video motion.
6. **Locate Minibrot** (period detection to find a centred mini-set and its zoom). Our `find_target` fails on Burning Ship and cubic sets; this is the method to study for a fix. Their docs say custom formulas have a much shallower usable depth than the Mandelbrot path, which matches what we saw.

Docs to read there before building any of these: `guide/shader-overview.md`, `guide/exploration-and-calculation.md`, `guide/visual-comparisons.md`.

## Suggested first build
Relief lighting plus stripe average as two new `shade` options in `render/zoom.py`, each logged as a feature in `data/videos.csv` (`shade` column). Post each once on a new target inside the recipe and read at 48 hours against the plain-shaded posts of the same week.
