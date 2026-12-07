# YouTube operations (`tools/yt_api.py` first; Chrome DOM scripts retired)

> **IMPORTANT (2026-12-07):** Programmatic Chrome DOM mutation inside YouTube Studio (`studio_helpers.js` hidden chunk-input `DataTransfer` uploads, `queue_select.js` bulk edits, `studio_resched.js` rapid row loops) is **DEPRECATED**. Driving 256+ chunked uploads and 163 deletions through Studio's DOM coincided with the Dec 2 Studio warning and velocity throttle.
>
> **Use `python3 tools/yt_api.py` (official Google OAuth 2.0 YouTube Data API v3 + YouTube Analytics API v2) for all pulls, reschedules, privacy changes, and uploads**, or upload manually via the YouTube mobile app when attaching trending licensed songs. See [RECOVERY_100K.md](../RECOVERY_100K.md).

Channel id `CH = UCGhF_Cz9We0LlKhHhxwLzQA`.

| Operation | Sanctioned Command (`tools/yt_api.py`) | Legacy Chrome Doc (Fallback Only) |
|---|---|---|
| Authorize OAuth 2.0 once | `python3 tools/yt_api.py auth` | — |
| Pull analytics + full Shorts list | `python3 tools/yt_api.py pull` | [01_pull.md](01_pull.md) (read-only) |
| Reschedule / clean title | `python3 tools/yt_api.py reschedule <id> --when-pt "YYYY-MM-DD HH:MM"` | [02_queue.md](02_queue.md) |
| Pull from queue (set Private) | `python3 tools/yt_api.py set-private <id> --reason "..."` | [02_queue.md](02_queue.md) |
| Full-quality upload + schedule | `python3 tools/yt_api.py upload <mp4> --id <id> --title "..." --when-pt "..."` | [03_upload.md](03_upload.md) (**retired**) |
| Apply full recovery schedule | `python3 tools/yt_api.py apply-plan data/recovery_schedule.csv` | — |

## Rules that apply to all of them

**Efficiency and tokens**
1. Open one tab (`tabs_context_mcp` with `createIfEmpty`), use it for everything, close it at the end.
2. Put a whole sequence in one `browser_batch`: navigate, wait, run script, read. A batch must stay on one site: `studio.youtube.com` and `www.youtube.com` need separate batches.
3. Read data with `javascript_tool` from the page's own objects, never from screenshots and never with `get_page_text` on a table. Each row element carries its record: `ytcp-video-row.video` on the content list, `yta-explore-table-row.row` in analytics.
4. A script result is cut near 1,000 characters. Store the text on `window` and return it in 950-character slices, all slices in one batch. Shorten in the page first (ids instead of titles, only the columns needed).
5. Results that contain `=` and `;` together can be blocked as "cookie/query string data". Return digits, spaces, pipes and plain words.
6. Take a screenshot only to find a control you have not clicked before, at `scale: 0.6`. Coordinates in these pages were measured in a 1568-wide viewport; if a click misses, take one screenshot and re-measure, do not guess twice.
7. Wait 5 s after a Studio navigation, 6 to 7 s for analytics pages. Tables render late; a script that finds nothing usually ran too early.
8. Nothing read in the browser reaches the repo unless it is written to a file. The moment a pull is complete, write it to `data/pulls/<UTC>.txt`.

**Accuracy**
9. Identify videos by YouTube id, never by title (titles repeat) and never by row position.
10. After every change, re-read the state from the page and compare with what was intended (each workflow has its check). Report the count before and after.
11. Studio's dialogs read typed times as **Eastern**. Plan files and `data/` are Pacific. Type PT + 3 h. The content list's `scheduledTimeSeconds` is epoch seconds and is the thing to check against.
12. After any queue or upload change: `python3 tools/ingest_studio.py <pull>`, `tools/sync_status.py`, `tools/build_library.py`, `tools/build_readme.py`, `tools/dupe_check.py --strict`.

**Limits (see AUDIT.md section 4)**
13. Out of the queue means **private**, logged in `data/pulled_from_queue.csv`. Never "Delete forever" without Jayce saying yes in chat for that list.
14. Do not change a public video, post or pin comments, or touch channel settings without his yes.
15. Do not click through a dialog you did not expect. Stop and report what it says.
16. If Chrome does not answer after two tries, stop and say so. Do the repo-only work and leave the rest.
