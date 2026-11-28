# 1080p replacement tracker

Procedure per video: `./run_hq.sh <id>` (render + split) -> upload the parts (tools/studio_scrape.md) with the same title, description and slot -> set the old 720p video to private -> tick it here and update `youtube_id` / `resolution` in data/videos.csv.

Done (everything publishing through Dec 1): y301, y303 (+dup y303d), n503 (+dup n503d), z101 (+dup z101d), z102, y305, n501, y302 (+dup y302d), n505, n506, y307, z112, y308, z104, s401-s409, jm01, ib01, mj01, mb01, tx01

Still to render, Rendered, not yet swapped: z113 (Dec 3 9:30 AM, old id b_cDMMlY2co), z109 if its render finished (Dec 4 3:30 PM, old id tzLsuGVtH_I)

Still to render, in publish order: y304 (60 s, about 10 chunks at 12 Mbps), z111, n504, z107, z105, n502, z106, n507, n508, n509, n510, z103, z108, z110

Cannot be re-rendered (older renderer, no spec): q02, q03, q04, q05, q06, q07, q08, q09, q10, q11. Replace the weakest with w101-w103 (hit variants); check the resolution of the rest.
