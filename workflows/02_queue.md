# 02. Change the queue

## Read the queue (no change)
`https://studio.youtube.com/channel/CH/videos/short?filter=%5B%7B%22name%22%3A%22VISIBILITY%22%2C%22value%22%3A%5B%22HAS_SCHEDULE%22%5D%7D%5D&sort=%7B%22columnType%22%3A%22date%22%2C%22sortOrder%22%3A%22ASCENDING%22%7D`
Wait 5 s. The footer (`.page-description`) reads "1-30 of N": N is the queue size. Each row: `r.video.videoId`, `r.video.title`, `r.video.scheduledPublishingDetails.scheduledPublishings[0].scheduledTimeSeconds`.

## Take videos out of the queue (bulk, sets them private)
Done on 2026-12-06 for 17 videos in 4 batches. 30 rows a page, so one pass per page that holds targets (sort ascending for the near ones, descending for the far ones).

1. Navigate to the queue URL above, wait 5 s, exec `js/queue_select.js` with `IDS` filled in. Its result lists the ids ticked on this page. The black bar shows "N selected": N must equal the number ticked.
2. Click **Edit** in the black bar (about x=360, y=222), then **Visibility** in the menu (about x=378, y=303). A panel opens with a dropdown already on **Private**. Do not change it.
3. Click **Update videos** (top right of the bar, about x=1491, y=223). A dialog asks "Are you sure?".
4. Tick **I understand the implications of this action** (about x=581, y=338), click **Update videos** in the dialog (about x=950, y=392). Wait 6 s.
5. Reload the queue URL. The footer total must have dropped by exactly N.

Steps 2 to 4 can go in one batch once the coordinates are confirmed by a first screenshot in the session.

Then add one row per video to `data/pulled_from_queue.csv` (date, id, title, when it was scheduled in ET, reason, `set private`) and run the repo commands in README rule 12.

**Never use More actions > Delete forever here** unless Jayce has approved that exact list in chat. Private is reversible: a private video can be scheduled again from its edit page.

## Re-date one scheduled video
Script: `js/studio_resched.js` (stores helpers in `localStorage.__claude_resched`; after each navigation run `eval(localStorage.__claude_resched)`).

Page: `https://studio.youtube.com/video/<ID>/edit`. Per video:
`__info()` (confirms id and title) -> `await __openVis()` -> `await __focusDate()`, type `Dec 14, 2026`, Return -> `__focusTime()`, type `6:30 PM`, Return -> `await __saveVis("Dec 14, 2026", "6:30 PM", "<first words of the title>")`.

Times typed here are Eastern. `__saveVis` refuses to save unless the dialog shows the expected date, time and title.

**Check.** Reload the queue list and compare each moved id's `scheduledTimeSeconds` with the intended time. No two videos at the same minute. Then `python3 tools/dupe_check.py --strict`.
