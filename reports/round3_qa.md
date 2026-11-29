# Round 3 QA (swarm_prompt section 6)

Measured by tools/r3_qa.py on the finals (ffprobe, ffmpeg ebur128 true peak, features/extract.py). Caption box from render/post.py's caption layer, checked against the safe area x 48-928, y 134-1497 (bottom 22% and right 14% kept clear); the HUD raises at render time if any item leaves that box. Franchise grep covers id, title, description, hashtags, caption, spin, series and every on-screen HUD string, case-insensitive, against: minecraft, mine craft, mojang, creeper, enderman, ender, nether, herobrine, notch, steve, redstone, diamond, obsidian, hunger games, hunger, mockingjay, katniss, peeta, district, tribute, capitol, cornucopia, odds be ever, may the odds, reaping, fortnite, pubg, battle royale, roblox, terraria, hytale, squid game, apex, warzone, valorant, portal, the end, speedrunner.

| id | res | fps | s | hook black | worst black s | loop seam | LUFS | true peak dBTP | caption box (safe) | title len | franchise hits | result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| r3_01 | 1080x1920 | 30/1 | 12 | 0.0 | 0.0 | 0.056 (not a loop) | -14.0 | -2.0 | [53, 470, 923, 592] (yes) | 53 | none | pass |
| r3_02 | 1080x1920 | 30/1 | 12 | 0.0 | 0.0 | 0.138 (not a loop) | -14.2 | -2.0 | [63, 470, 913, 612] (yes) | 55 | none | pass |
| r3_03 | 1080x1920 | 30/1 | 12 | 0.0 | 0.0 | 0.106 (not a loop) | -14.0 | -1.9 | [54, 470, 922, 588] (yes) | 49 | none | pass |
| r3z_01 | 1080x1920 | 30/1 | 10 | 0.0 | 0.0 | 0.032 (loops) | -14.0 | -2.2 | [48, 470, 928, 601] (yes) | 34 | none | pass |
| r3z_02 | 1080x1920 | 30/1 | 10 | 0.0 | 0.0 | 0.019 (loops) | -14.0 | -2.7 | [52, 470, 924, 592] (yes) | 57 | none | pass |
