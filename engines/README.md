# Fractal engines

Other people's fractal generators, one per kind of picture. `engines/get.sh` clones them into this folder; the clones are ignored by git, so the repo stays small and their licences stay theirs. `render/zoom.py` stays the production renderer.

```
engines/get.sh                  # what is here, what is missing
engines/get.sh fractalshades    # clone one
engines/get.sh all              # clone all eight (several GB)
```

| folder | upstream | kind of fractal | runs in a cloud session? | use it for |
|---|---|---|---|---|
| `fractalshades/` | gbillotey/Fractalshades (MIT, Python) | Mandelbrot, Burning Ship and others at extreme depth (perturbation), relief and lighting shaders | Python, CPU. `pip install fractalshades` failed to build in the cloud session on Python 3.13 (2026-12-06); untested elsewhere | First to try locally. Deep zooms past what `zoom.py` reaches, Burning Ship targets, lit surfaces |
| `rff_super/` | superfractal/RFF_Super (GPLv3, C++/Vulkan) | Deep Mandelbrot with a large shader stack and a video timeline | No: Windows + Vulkan GPU, GUI | Look reference (`insights/rff_super.md`); hand renders on a Windows GPU machine |
| `rff2/` | Merutilm/RFF-2.0 | The renderer RFF_Super is built on | No (same stack) | Reading the perturbation and minibrot-location code without the fork's extras |
| `xaos/` | xaos-project/XaoS | Real-time zoomer, many formulas (Mandelbrot powers, Newton, Barnsley, Phoenix, Magnet) | Needs a build and a display | Scouting targets and formula families fast before rendering them properly |
| `mandelbulber2/` | buddhi1980/mandelbulber2 | 3D fractals: Mandelbulb, Mandelbox, IFS, with animation | Heavy; has a CLI, needs a build | 3D fly-throughs if the 3D format is retried |
| `fragm/` | 3Dickulus/FragM | GLSL fragment-shader fractals (2D and 3D distance estimators) | Needs a GPU | Shader experiments; many formula examples |
| `pyspace/` | HackerPoet/PySpace (MIT, Python + GLSL) | Ray-marched 3D fractals from composable folds | Needs OpenGL | Small, readable 3D fractal code |
| `flam3/` | scottdraves/flam3 (GPLv3, C) | Flame fractals (the Electric Sheep algorithm) | Yes after a build: CLI renderer | A completely different picture family for the non-formula slot |

Licences are stated only where I read the licence file (Fractalshades, PySpace, flam3, RFF_Super). Read each upstream licence before using its code.

Rules:
- These are plain clones of the upstream repos (`engines.txt` lists them with the commit that was read), not forks on Jayce's account. To use a fork instead: fork it on GitHub and change the repo name in `engines.txt`.
- **Do not copy code from a GPL engine into this repo** (this repo is MIT). Calling an engine as a separate program to render frames is fine. Reimplementing a technique is fine.
- Anything rendered with an engine still follows OPTIMAL.md and passes `tools/dupe_check.py --strict`, and its row in `data/videos.csv` records the engine in `notes`.
- An engine earns a place in production only after one video made with it has been posted and read at 48 hours.
