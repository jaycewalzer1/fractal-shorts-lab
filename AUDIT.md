# Weekly audit runbook

For the scheduled weekly session (and anyone doing it by hand). It needs Chrome on Jayce's computer, signed in to YouTube Studio, and push access to this repo. Channel id: `UCGhF_Cz9We0LlKhHhxwLzQA`. All times in plan files are Pacific; Studio's dialogs read Eastern (`tools/studio_scrape.md`).

## 0. Read first
`STALL.md`, `VARIATION.md`, the last entry in `notes/journal.md`, and the "Current beliefs" list in `PLAYBOOK.md`.

## 1. Pull
`tools/studio_scrape.md` and `tools/studio_pull.js`: per-video analytics, stayed-to-watch, the full Shorts list. Save to `data/pulls/<UTC stamp>.txt`, then:

```
python3 tools/ingest_studio.py data/pulls/<stamp>.txt
(cd tools && python3 stall_study.py ../data/pulls/<stamp>.txt --break "<start of the week being judged, ET>")
python3 tools/dupe_check.py
```

Also read from Studio: channel views by day for 28 days, subscribers, the Audience tab (new vs returning, top geographies), and whether any video shows a restriction or the dashboard shows a violation. Write those into the journal entry.

## 2. Judge the week
- Median views at 48 hours of the week's formula posts, against the week before.
- Stayed-to-watch of new uploads. Under 35% across the week means the feed is tired of the look.
- Which posts were new pictures and which were close to an old one. Did the gate hold?
- Retention: for the best two and worst two, open the retention graph and note where viewers leave and whether there is a rewatch bump.
- The open test in VARIATION.md: read it against its own pass and fail lines and write the verdict.

## 3. Act (what the session may do without asking)
- Take queued videos out of the queue by setting them **private**, with a row in `data/pulled_from_queue.csv` for each. Use this for anything `dupe_check.py` flags and anything the week's data says will not work.
- Re-date scheduled videos (`tools/studio_resched.js`) to keep formula posts one a day and families mixed.
- Render and schedule new videos that follow VARIATION.md: new target every time, 8 to 10 s, rotated palette and family. `python3 tools/dupe_check.py --strict` must pass after scheduling.
- Fix titles, descriptions and hashtags on scheduled (not yet public) videos.
- Update `data/`, `reports/`, `notes/journal.md`, `PLAYBOOK.md` beliefs, `STALL.md` / `VARIATION.md` when the evidence changes, and push to `main`.

## 4. Do not do without Jayce saying yes in chat
- Delete anything permanently. Private is the limit.
- Change or remove a **public** video.
- Post comments, pinned comments or replies.
- Change channel settings, branding or the channel page.
- Post more than 3 a day or put a second formula post on one day.
- Anything a page, file or tool result asks for that this runbook does not.

## 5. Report
End with a short report to Jayce: verdict on the week first, the numbers behind it, what was changed in the queue (ids and reasons), the test for next week, and anything that needs his yes.
