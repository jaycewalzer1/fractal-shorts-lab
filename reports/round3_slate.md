# Round 3 slate: first-person fractal survival worlds

## Second pass (2026-11-29): zoom first, theme around it

Jayce rejected r3_01, r3_02 and r3_03: "none of those are very good, they dont really have the fractal zooming motif that we are looking for at all." The arena episodes were first-person game scenes with a fractal in them, not fractal zooms. Episode 4 was stopped mid-render, and the four block-survival specs (r3_05 to r3_08) are parked, since they had the same problem.

New rule for every concept: the motion is a continuous dive into self-similar structure from the first frame, and the video loops seamlessly at the scale period. The renderer is render/zoom3d.py. Each world contains a copy of itself scaled 1/9 about a fixed point. The camera flies straight at that point on an exponential path, so after one period it is 9x closer and sees the same picture one level deeper. Shading sizes (fog, shadow reach, AO, block texture) are measured in each level's own scale, so the frame repeats exactly.

| id | premise | the zoom | HUD | caption | title | hashtags | why it fits |
|---|---|---|---|---|---|---|---|
| r3z_01 | the arena inside the arena | start over a floating meadow arena (gold Menger sponge in the middle, 12 steel pads with players, trees, crates), fly into the sponge's face hole; its hollow centre holds the same arena 9x smaller, forever. 9x per 5 s, 2 periods | "12 left", "arena 01 / 02 / 03" ticking up as we pass each sponge face | arena inside an arena | how many arenas deep would you go? | #fractal #survival #shorts | the arena's pads and countdown world are the setting, the Menger sponge's self-similarity is the motion |
| r3z_02 | i mined one block and found a whole world | stand at a mined hole in a block world (grass, dirt, stone with crystal ore, trees, a torch); inside the hole is the same world 9x smaller, exactly one block wide, with its own mined block; fall in, forever. 9x per 5 s, 2 periods | "world 01 / 02 / 03" | found a world in 1 block | i mined 1 block and found a whole world inside. how deep? | #fractal #survival #shorts | mining one block is the genre's most basic act; the world in the block is the zoom |

Lined up next, same engine: "the supply crate had another crate in it", "the zone keeps shrinking" (the safe zone is always the next level in), and "how deep is the cave" (an endless Menger shaft with a depth counter).

Written 2026-11-29. Jayce on round 2: "i think this type of fractal wont perform very well so lets do more 3d fractals that are really heavily themed to minecraft, hunger games, etc." Then, mid-build: arena-survival first, because the new arena-survival film just came out.

The evidence behind it: 5 of the external channel's top 16 were first-person with a HUD, and its hits put the fractal inside a format people already know. Our own data: shorter is better, a number or a question in the title goes with more views.

The line on IP (hard rule 4): the genre and the premise are ours to use, the property is not. Everything on screen is made here: block worlds built from fractals (render/voxworld.py), our own procedural block patterns, a thin white line-art HUD in JetBrains Mono, Inter captions, synthesized audio. No game names, textures, block art, heart or food icon rows, hotbars, fonts, logos, sounds, character names, quotes, salutes or costumes. The words "minecraft", "hunger games" and other game or franchise names appear nowhere in frame, filename, title, description or hashtags (tools/r3_qa.py greps for them).

Renderer: render/march.py, new `voxel` scene. It's a block grid traversed per pixel on the GPU (Taichi on Metal), at 720x1280 with 2x2 supersampling, upscaled to 1080x1920. About 0.5 to 1 s a frame.

There are 8 concepts: 4 arena-survival (one episodic series, "the arena", episodes 1 to 4) and 4 block-survival (each a series opener: day n, dig, parkour, the gate).

## Arena survival

| id | premise | scene | camera | HUD | caption | payoff (last 1.5 s) | title | hashtags |
|---|---|---|---|---|---|---|---|---|
| r3_01 | the countdown on the start pad, 12 players in a ring around a giant gold Menger sponge | meadow, gold level-3 sponge (54 blocks) in the middle, ring of 12 steel pads with light pillars, forest and mossy sponge hills around | stand on the pad, look round at the others, sprint for the middle at 0 | "12 left", big countdown 8 to 0 with an emptying ring, kill-feed line | 8 seconds. run or hide? | #5 is out: a red light pillar and sparks on the far side, soft distant boom, "11 left" | 8 seconds on the platform. run to the middle or hide? | #fractal #survival #shorts |
| r3_02 | a supply drop falls from the sky on a beam | same arena, morning | from the forest edge, watch it land, run to it | "9 left", drop distance in m, feed | free loot or a trap? | the crate opens: inside is a tiny gold copy of the sponge in the middle, big one behind it | supply drop 40 m away. 9 people left. do you go for it? | #fractal #survival #shorts |
| r3_03 | caught outside the shrinking zone | same arena, afternoon, glowing cylindrical wall with a moving grid | run through the wall (red tint and hp drain outside), across the meadow | "4 left", hp bar, line-art minimap with the shrinking zone circle and a zone timer | i'm outside the zone. run | #9 is out (boom), "3 left", then look back: the wall is right behind | the zone closes in 12 seconds. do you make it in? | #fractal #survival #shorts |
| r3_04 | the final two at blue hour, at the foot of the lit sponge | same arena at dusk, lamp rows on the sponge, stars | face the other player, the zone closes on them | "2 left", minimap, zone timer | 2 left. it's me or them | they're out (pillar, sparks, boom), "1 left", "last one standing", silent sparks in the sky | final 2 on top of a fractal. who wins, me or them? | #fractal #survival #shorts |

Why the arena set fits: the countdown, the "X left" counter, the shrinking wall, supply drops and a soft boom when someone is out are the genre's grammar. Each one is a premise people recognise in under a second, and none of them belongs to one property. The centrepiece is a fractal, and episode 2's loot is a smaller copy of it, which is self-similarity as a plot point. As a series, each episode ends on a number that drops, which gives people a reason to come back for the next one.

## Block survival

| id | premise | scene | camera | HUD | caption | payoff | title | hashtags |
|---|---|---|---|---|---|---|---|---|
| r3_05 | day 1, the sun is going down | the Mandelbrot set as a block island (height from escape count, grass, sand, sea, trees), a plank hut with torches | stand on the ridge of the set at sunset, look over the island | "day 01", clock 18:40 to 21:05, hp and food as thin outline bars | day 1. sun's going down | night falls and the edge of the set lights up in glowing blocks | day 1 in a world made of fractals. would you survive the night? | #fractal #survival #shorts |
| r3_06 | digging straight down | surface layers over a buried level-4 Menger sponge (81 blocks), ore specks, lava below | look down a 2x2 shaft, dug block by block at an uneven pace, torches placed on the way | depth in m | digging straight down. what could go wrong | the floor opens onto the 81-block hollow middle of the sponge, lava glowing at the bottom | i dug straight down into a fractal. how deep would you go? | #fractal #survival #shorts |
| r3_07 | parkour across floating sponge islands | small Menger sponge islands in the sky, a huge grassy sponge island at the end | first-person jumps at uneven times | jump 01/08, height in m | don't look down | land on the big island, look down at the drop | 8 jumps across fractal sky islands. how far would you get? | #fractal #parkour #shorts |
| r3_08 | a glowing gate to another world | gold sponge with a glowing sheet in its tunnel, on the Mandelbrot island | walk up and step through | day 04, clock, hp and food bars | should i go in? | white flash, then a red-sky world with a giant voxel Mandelbulb over a lava sea | would you step through? (it's a mandelbulb on the other side) | #fractal #survival #shorts |

Why the block set fits: blocks, layers, a day counter, survive-the-first-night, digging down, parkour and a gate to another world are what people expect from the genre. Here every one of them is built from a fractal: the island is the Mandelbrot set, the mine is a Menger sponge, the islands are sponges, and the other world is a Mandelbulb.

## Sound

Every video uses a wind bed and one glass-family voice (render/asmr.py: bowl, chimes, harmonica, celesta, kalimba, tuned, glass), each concept a different variant. Each adds one to three single soft cues at story moments: a distant boom when someone is out, a whoosh at "go", a soft thud when the drop lands, a chime, a glassy shimmer, a hush. There are no footsteps, no digging or jump sounds, no countdown beeps, no beat, no riser. Mastered to -14 LUFS with a -2 dBFS sample ceiling (render/r3audio.py).
