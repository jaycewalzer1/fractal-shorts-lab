# 100K+ Views/Day Recovery & Scaling Playbook

Built Dec 7, 2026 after the forensic audit of `UCGhF_Cz9We0LlKhHhxwLzQA` (`@jjwalzer`).

## 1. Why the Channel Stalled at ~850 Views (And Why 100K+/Day Is Reachable)

On Dec 1, the channel hit **101.4K views/day** across spaced 8–9s zooms (`opt10` 34.9K at 52.1% Stayed-to-Watch, `opt00` 28.4K at 52.8% Stayed-to-Watch, `t08` 31.0K, `sc01` 29.0K). On Dec 2 at 12:30 PM ET, new uploads hit a ~600–1,300 view ceiling (`opt06` 903 and `opt01` 581 as of Dec 7 morning).

Three interacting causes produced the cliff:
1. **Frame-0 Perceptual Duplication & Seed-Cohort Fatigue:** Every Mandelbrot video opened on the exact same `(-0.75 + 0j, width=3.0)` black-center cardioid (`30%–43%` black) at 3–5 posts/day. With 98.3% non-subscriber traffic, the seed cohort saw 5–10 near-identical Frame-0 openings per 72 hours and swiped immediately (`Stayed-to-Watch` fell monotonically: `56.8%` → `52.8%` → `34.4%` → `28.3%` → `21.2%` → `18.8%`).
2. **Literal Clones, Target Reuses & Off-Niche Brick Sims:** Two exact hit clones (`CT8vCborduo` 831 views, `1kOeTmutfhs` 1,078 views) tripped YouTube's Oct 2026 duplicate suppression filter despite 223% peak retention, while off-niche brick/ball sims (`396–671` views) diluted the seed audience.
3. **256-Upload Chrome DOM Churn & Dec 2 Studio Warning:** Five back-to-back queue re-upload waves via DOM chunk-stitching (`studio_helpers.js`), hitting the daily upload limit, and permanently deleting 163 videos in 48 hours triggered YouTube's velocity/anti-abuse scrutiny.

**How we surpass 100K views/day sustainably:**
- Not by spamming 5 flat clones/day (`5 x 800 = 4K/day`), nor by staying trapped at 30K/video.
- By lifting **Stayed-to-Watch from `45–52%` into `60–70%+`** and **loop completion past `160%`** across **2 visually distinct Shorts/day** (`2/day x 50K–150K = 100K–300K/day`):
  - **3D Normal-Map Relief + Specular Highlights + Stripe Filigree** (`shade: "relief_stripe"` in `render/zoom.py`) replaces flat 2D bands.
  - **Unique, Low-Black Frame 0 (`hook_black_frac < 0.12`, rotated/zoomed openings, velvet jewel interiors)** passes our 64-bit `dHash` perceptual deduplication gate (`tools/dupe_check.py`).
  - **6 Rotating Mathematical Families** (`mandelbrot`, `newton5` $z^5-1$, `multibrot4` $z^4+c$, `julia` exact dragon loops, `newton4` $z^4-1$, `multibrot3` $z^3+c$) — building on the **38.5K** Newton and **32.7K** Cubic hits.
  - **Phase-Locked Seam Color Alignment (`color_phase_lock: true`)** eliminates the 18–27pt color-jump drop at the loop wrap.
  - **Zero Chrome DOM Injection:** All programmatic pulls, reschedules, and uploads now run through Google's official OAuth 2.0 **YouTube Data API v3 + YouTube Analytics API v2** (`tools/yt_api.py`), paired with manual mobile-app uploads for trending licensed songs.

---

## 2. Immediate Execution Steps

### Option A: Automated via Official YouTube API (`tools/yt_api.py`) — Recommended
1. Put a Google Cloud **Desktop App** OAuth `client_secret.json` (with *YouTube Data API v3* and *YouTube Analytics API* enabled) at `~/.config/fractal-shorts-lab/client_secret.json`.
2. Authorize once and apply the entire zero-flag recovery schedule + upload `nx01`–`nx06`:
   ```bash
   .venv/bin/python tools/yt_api.py auth
   .venv/bin/python tools/yt_api.py apply-plan data/recovery_schedule.csv --dry-run
   .venv/bin/python tools/yt_api.py apply-plan data/recovery_schedule.csv
   .venv/bin/python tools/yt_api.py pull
   ```

### Option B: 2-Minute Manual Triage Today (Before 3:30 PM ET, Dec 7)
If you don't set up the GCP OAuth client before **3:30 PM ET today**, do these 3 manual changes in a normal, un-instrumented browser tab (keep Chrome extensions/agents off Studio):
1. **Unschedule / Set Private off-niche sims:** `LhVMthI8hQE` (scheduled tonight Dec 8 12:00 AM ET), `Jw8uZLK0rxE`, `K8oHC82oY-4`, `_-kWe2dY1-w`, `BQcCRR9IbdQ`, `Osyhg6KOHXQ`, and gated `sp14b/c/d` (`hckMgTzY-hI`, `90LgOtYMcyY`, `ro56nA8J1Rg`).
2. **Protect the 78-Hour Quiet Reset (No posts until Wed Dec 9, 6:30 PM ET):**
   - Move `Td5tj26yL4o` (`z111cg`, scheduled **today Dec 7, 3:30 PM ET**) → **Sat Dec 19, 6:30 PM ET**.
   - Move `FhlQDjUrpZc` (`sp12`, scheduled **Tue Dec 8, 12:30 PM ET**) → **Fri Dec 18, 12:30 PM ET** and remove `#burningship #fractal #shorts` from its title.
3. **Space Dec 9–15 to 1 Short/Day at 6:30 PM ET (Alternating Families):**
   - **Wed Dec 9, 6:30 PM ET:** `mx03` (`aVLFKB4hanw` — *Julia set zoom: 4.3 billion x in 9 seconds*)
   - **Thu Dec 10, 6:30 PM ET:** Upload `videos/nx01/video.mp4` (*3D Mandelbrot zoom, gold/obsidian relief*)
   - **Fri Dec 11, 6:30 PM ET:** Upload `videos/nx02/video.mp4` (*5-root Newton fractal zoom, cyber-orchid 3D relief*)
   - **Sat Dec 12, 6:30 PM ET:** `mx02` (`sKg1zM6PaeQ` — *Mandelbrot north bulb: 13 billion x in 9 seconds*)
   - **Sun Dec 13, 6:30 PM ET:** Upload `videos/nx03/video.mp4` (*Quartic Mandelbrot $z^4+c$ 3D emerald-gold spiral*)
   - **Mon Dec 14, 6:30 PM ET:** `mx05` (`dxV0tN6Wv68` — *Julia frost: 2.1 billion x in 9 seconds*)
   - **Tue Dec 15, 6:30 PM ET:** Upload `videos/nx04/video.mp4` (*Julia dragon 3D solar-flare exact loop + glass ASMR*)
   - *(Upload `nx05` and `nx06` from your phone app or via `yt_api.py` into Dec 16–17 as Phase 2 ramps to 2/day!)*

---

## 3. Decision Gates (Dec 12 & Dec 16 Checkpoints)

- **Gate 1 (Sat Dec 12 — 48h reads on `mx03` and `nx01`):**
  - If `Stayed-to-Watch` rebounds from `18–30%` to **`>= 45%`** and views clear **`10K+`**: saturation was the primary drag; proceed with Phase 2 (`2 Shorts/day` starting Dec 16, mixing 1 synth-riser upload via `yt_api.py` + 1 phone-app trending-song upload).
  - If `Stayed-to-Watch >= 45%` on `nx01`/`nx02` **but views stay capped under `1,500`**: the Dec 2 Studio velocity throttle is still decaying. Pause scheduled desktop uploads for 5 days and post `nx03` manually from the **YouTube mobile app** with a trending ambient/electronic audio track at 15% mix volume under the original audio.
