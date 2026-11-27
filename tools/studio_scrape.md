# Pulling numbers from YouTube Studio

Done in a logged-in browser. No API key needed.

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
