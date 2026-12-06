# 01. Pull the numbers

Read-only. Three page visits, three batches, then one more batch per 10 KB of text to read out.

Scripts: `js/studio_pull.js` (defines `__fslGrab`, `__fslDump`; results live in `localStorage` so they survive navigation; re-exec the file after each navigation).

**Batch 1, per-video performance.** Navigate, wait 6 s, exec `studio_pull.js`, then `await __fslGrab('perf')`.
```
https://studio.youtube.com/channel/CH/analytics/tab-content/period-default/explore?entity_type=CHANNEL&entity_id=CH&time_period=4_weeks&explore_type=TABLE_AND_CHART&metrics_computation_type=DELTA&metric=EXTERNAL_VIEWS&granularity=DAY&t_metrics=EXTERNAL_VIEWS&t_metrics=AVERAGE_WATCH_TIME&t_metrics=AVERAGE_WATCH_PERCENTAGE&t_metrics=SUBSCRIBERS_NET_CHANGE&t_metrics=SHARINGS&t_metrics=COMMENTS&dimension=VIDEO&o_column=EXTERNAL_VIEWS&o_direction=ANALYTICS_ORDER_DIRECTION_DESC
```

**Batch 2, stayed to watch** (errors if combined with the metrics above). Same URL with
`t_metrics=EXTERNAL_VIEWS&t_metrics=SHORTS_FEED_IMPRESSIONS_VTR&t_metrics=SHORTS_FEED_IMPRESSIONS&t_metrics=RATINGS_LIKES`. Then `await __fslGrab('stayed')`.
"Shown in feed" comes back empty; stayed-to-watch (`SHORTS_FEED_IMPRESSIONS_VTR`) is the column that matters.

**Batch 3, the content list.** `https://studio.youtube.com/channel/CH/videos/short`, wait 5 s, exec, `await __fslGrab('content')`. It pages through every row itself (30 a page) and returns the count. Expect public + scheduled + private to add up to the footer total.

**Read out.** In one batch: `__fslDump(0)`, `__fslDump(1)`, ... until `END`. Write the pieces, joined, to `data/pulls/<UTC stamp>.txt`. Private unscheduled rows can be left out of the file.

**Channel totals, in the same session if the audit needs them.**
- By day: the explore URL with `dimension=DAY&o_column=DAY&t_metrics=EXTERNAL_VIEWS&t_metrics=SUBSCRIBERS_NET_CHANGE&t_metrics=SHORTS_FEED_IMPRESSIONS_VTR`, read `yta-explore-table-row.row`.
- Audience (new vs returning, countries, age): `.../analytics/tab-build_audience/period-4_weeks`, here `get_page_text` is fine (one read, about 1.5 KB).
- Violations: the dashboard `https://studio.youtube.com/channel/CH`, search `document.body.innerText` for `violation|strike|warning`. Per-video restrictions show in the content list's Restrictions column.

**Then, in the repo:**
```
python3 tools/ingest_studio.py data/pulls/<stamp>.txt
python3 tools/sync_status.py
(cd tools && python3 stall_study.py ../data/pulls/<stamp>.txt --break "<YYYY-MM-DD HH:MM> ET")
python3 tools/build_library.py
python3 tools/build_readme.py
python3 tools/dupe_check.py
```

**Check.** `ingest_studio.py` prints how many snapshot rows it added: it must equal the public count. The analytics table shows at most about 45 rows; videos with almost no views can be missing from `perf` and still be in `content`.

The 28-day analytics window ends yesterday. Same-day posts appear only in the content list's view count.
