# 04. Retention, descriptions, per-day views

All read-only.

## Retention curve
Script: `js/retention.js`. Page: `https://studio.youtube.com/video/<ID>/analytics/tab-overview/period-default`, wait 7 s, exec. One batch can do three videos (navigate, wait, exec, three times).

Result: `n 100 top 225 pcts 131 209 212 ...`: 100 values across the video, percent of viewers present (over 100 means rewatched). Append to `data/retention.csv`:
`<ID>,<UTC stamp>,since_published,<the numbers>`.

Which videos: each week's best two and worst two, and any video about to be decomposed. Then `python3 tools/build_library.py` and, for a video with a file, `python3 tools/decompose.py <id>`.

How to read it (from the four pulled on 2026-12-06): the curve starts near 130%, jumps to 210-245% within the first tenth, falls about 14 points a second, and steps down 18 to 27 points in the last tenth. The step is the loop seam. A smaller step means a better loop. A cliff anywhere else is a dead second: look at that second in `series.csv`.

## Descriptions and hashtags
Script: `js/descriptions.js` on the unfiltered content list. Read `__Xd(0)...` until `END`, write to `data/descriptions.txt` under a `#pulled_at` line. Needed once per new public video; `build_library.py` falls back to `data/videos.csv` when a video is not in the file.

## Views by day for one video
`https://studio.youtube.com/video/<ID>/analytics/tab-overview/period-default/explore?entity_type=VIDEO&entity_id=<ID>&time_period=4_weeks&explore_type=TABLE_AND_CHART&metric=EXTERNAL_VIEWS&granularity=DAY&t_metrics=EXTERNAL_VIEWS&t_metrics=SHORTS_FEED_IMPRESSIONS_VTR&dimension=DAY&o_column=DAY&o_direction=ANALYTICS_ORDER_DIRECTION_DESC`
Wait 6 s, then:
```
[...document.querySelectorAll('yta-explore-table-row')].map(r=>r.row).filter(x=>x&&x.dimensionCell).map(x=>x.dimensionCell.id+':'+x.metricCells.map(c=>c.absoluteValue).join('/')).join(' | ')
```
A healthy Short here shows one spike the day after posting, then 1-2K a day. No spike by 48 hours means it was not picked up.

## The public page
`https://www.youtube.com/channel/CH` in its own batch (different site). One screenshot at `scale: 0.5` is enough to check the banner, the tabs and the first shelf.
