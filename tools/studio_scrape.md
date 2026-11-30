# Pulling numbers from YouTube Studio

Done in a logged-in browser. No API key needed.

## The scripted pull (2026-11-30)
`tools/studio_pull.js` does everything below in three page visits (analytics URL A, stayed URL B, Content > Shorts)
and keeps results in localStorage between them; `tools/ingest_studio.py` turns the dump into `data/snapshots.csv`
rows, `data/studio_content.csv`, and an id reconciliation. Steps are in the header of the .js file. Video ids come
from each table row's `row.dimensionCell.id` (the row DOM has no links until hovered).

## Scheduling gotcha
The upload dialog reads typed schedule times as **Eastern**, while every plan file is Pacific: type PT + 3 h.
The content list and `scheduledTimeSeconds` are unambiguous (epoch seconds); check against those.
The same holds on a video's edit page (the visibility dialog): `tools/studio_resched.js` re-dates a scheduled video there without re-uploading.

## Per-video table (Advanced mode)
Open Analytics > Content > Advanced mode once by clicking through (direct links sometimes error until the session has opened Advanced mode normally). Then load, with CH = channel id:

```
https://studio.youtube.com/channel/CH/analytics/tab-content/period-default/explore?entity_type=CHANNEL&entity_id=CH&time_period=4_weeks&explore_type=TABLE_AND_CHART&metrics_computation_type=DELTA&metric=EXTERNAL_VIEWS&granularity=DAY&t_metrics=EXTERNAL_VIEWS&t_metrics=AVERAGE_WATCH_TIME&t_metrics=AVERAGE_WATCH_PERCENTAGE&t_metrics=SUBSCRIBERS_NET_CHANGE&t_metrics=SHARINGS&t_metrics=COMMENTS&dimension=VIDEO&o_column=EXTERNAL_VIEWS&o_direction=ANALYTICS_ORDER_DIRECTION_DESC
```

and a second pass for stayed-to-watch (it errors when combined with the metrics above):

```
...&t_metrics=EXTERNAL_VIEWS&t_metrics=SHORTS_FEED_IMPRESSIONS_VTR&t_metrics=SHORTS_FEED_IMPRESSIONS&dimension=VIDEO...
```

Read the table text from `document.querySelector('yta-explore-table').innerText`.

Notes: the 28-day window ends yesterday, so same-day posts lag. The Content list page shows a more current view count; both are stored (`views_analytics_28d`, `views_content_list`).

## Schedule times
On the Content > Shorts list, each row element carries its data:
`row.video.scheduledPublishingDetails.scheduledPublishings[0].scheduledTimeSeconds`

## Full-quality uploads past the 3.8 MB tool cap

The browser upload tool carries at most 3.8 MB per call, which is why early uploads were squeezed to 720p at ~3 Mbps (Studio shows them as SD). Workaround:

1. `./run_hq.sh <ids>` renders 1080x1920 at ~16 Mbps into `out/hq/` and splits each file into 3.5 MB parts in `out/chunks/`.
2. On the Studio page, add a throwaway `<input type=file>` that pushes each chosen file's bytes onto `window.__parts`.
3. Send the parts to that input one call at a time.
4. In the page: sort the parts by name, join them into one `File`, check the byte count against the local file, put it on Studio's own upload input with a `DataTransfer`, and fire `change`. Studio then uploads the stitched file as normal (checked once by SHA-256: identical to the local file).

Keep each automation batch to one or two videos. Longer batches outlive the tool's timeout and keep running unseen.

2026-11-30: the tool now takes up to 10 MB per call (the total across the call, or across one batch of calls). 4.8 MB parts, two per call, halve the number of calls: `python3 tools/formula_upload_plan.py --chunk` splits that way. A call that goes over is refused whole and uploads nothing.

## Upload helpers (saved 2026-11-27)
`tools/studio_helpers.js` holds the chunked-upload helpers. Exec its contents in the Studio tab after every full navigation.
After `__done()`, wait until `__uploading()` returns `idle` before `__close()` or navigating, or the upload dies.
