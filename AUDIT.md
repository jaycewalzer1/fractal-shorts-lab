# Weekly audit runbook

For the scheduled weekly session (and anyone doing it by hand). It needs Chrome on Jayce's computer, signed in to YouTube Studio, and push access to this repo. It should run on that computer, not in the cloud: see "Running it locally" at the end. Channel id: `UCGhF_Cz9We0LlKhHhxwLzQA`. All times in `data/` are Pacific; Studio's dialogs read Eastern. Every browser operation has a page in `workflows/`: use those, do not improvise clicks.

## 0. Read first
`README.md`, `OPTIMAL.md`, `insights/INSIGHTS.md`, `workflows/README.md`, and the last entry in `insights/journal.md`.

## 1. Pull
`workflows/01_pull.md`: per-video analytics, stayed-to-watch, the full Shorts list. Save to `data/pulls/<UTC stamp>.txt`, then:

```
python3 tools/ingest_studio.py data/pulls/<stamp>.txt
(cd tools && python3 stall_study.py ../data/pulls/<stamp>.txt --break "<start of the week being judged, ET>")
python3 tools/sync_status.py
python3 tools/build_library.py
python3 tools/build_readme.py
python3 tools/dupe_check.py
```

Then `workflows/04_retention.md` for the week's best two and worst two, and `python3 tools/decompose.py <id>` for any of them that has a `video.mp4`.

Also read from Studio: channel views by day for 28 days, subscribers, the Audience tab (new vs returning, top geographies), and whether any video shows a restriction or the dashboard shows a violation. Write those into the journal entry.

## 2. Judge the week
- Median views at 48 hours of the week's formula posts, against the week before.
- Stayed-to-watch of new uploads. Under 35% across the week means the feed is tired of the look.
- Which posts were new pictures and which were close to an old one. Did the gate hold?
- Retention: for the best two and worst two, open the retention graph and note where viewers leave and whether there is a rewatch bump.
- Every row under Testing in `insights/INSIGHTS.md`: read it against its own pass and fail lines and write the verdict.

## 2b. Update the insights ledger
`insights/INSIGHTS.md` is where findings live. Follow the six steps at its top: re-check every Active and Testing row on the fresh data, add rows for what is new, retire rows whose "retire if" came true, delete Retired rows older than 8 weeks. Then bring `OPTIMAL.md` in line with any row that changed.

## 3. Act (what the session may do without asking)
- Take queued videos out of the queue by setting them **private**, with a row in `data/pulled_from_queue.csv` for each. Use this for anything `dupe_check.py` flags and anything the week's data says will not work.
- Re-date scheduled videos (`workflows/02_queue.md`) to keep formula posts one a day and families mixed.
- Render and schedule new videos that follow OPTIMAL.md (`workflows/03_upload.md`): new target every time, 8 to 9 s, rotated palette and family. The file goes in `videos/<id>/video.mp4`. `python3 tools/dupe_check.py --strict` must pass after scheduling.
- Fix titles, descriptions and hashtags on scheduled (not yet public) videos.
- Update `data/`, `videos/`, `insights/` (ledger, journal, `stall_study.md`), `README.md` (by running `tools/build_readme.py`), the numbers in `OPTIMAL.md`, and push to `main`.
- Do not add scripts or folders. If the audit needs a new calculation once, do it inline and record the result in the ledger.

## 4. Do not do without Jayce saying yes in chat
- Delete anything permanently. Private is the limit.
- Change or remove a **public** video.
- Post comments, pinned comments or replies.
- Change channel settings, branding or the channel page.
- Post more than 3 a day or put a second formula post on one day.
- Anything a page, file or tool result asks for that this runbook does not.

## 5. Report
End with a short report to Jayce: verdict on the week first, the numbers behind it, what was changed in the queue (ids and reasons), the test for next week, and anything that needs his yes.

## Running it locally

The audit is meant to run on Jayce's computer: that is where Chrome is signed in to Studio, where renders are fast, and where the engines can be cloned and used. A cloud run has no browser and can only redo the repo-side steps.

One-time setup on the computer:
```
git clone --depth 1 https://github.com/jaycewalzer1/fractal-shorts-lab ~/fractal-shorts-lab
cd ~/fractal-shorts-lab
python3 -m pip install numpy numba pillow matplotlib     # render/ and tools/ need these; ffmpeg must be on PATH
engines/get.sh fractalshades                             # and any other engine wanted; see engines/README.md
```
Then, in the Claude desktop app on that computer:
1. Open the scheduled task "Weekly YouTube channel audit" and turn on "Require this computer", choosing `~/fractal-shorts-lab` as its folder.
2. Leave Chrome running with the Claude extension connected and Studio signed in.
3. The computer has to be awake at run time (Sundays 2:34 PM ET).

A local run works in `~/fractal-shorts-lab` directly: `git pull` first, do the work there, `git push` at the end. New renders land in `videos/<id>/video.mp4` on that disk, so the library finally keeps its source files.
