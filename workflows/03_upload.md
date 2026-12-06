# 03. Upload and schedule

Before anything: the video follows `OPTIMAL.md`, its row is in `data/videos.csv`, the file is `videos/<id>/video.mp4` at 1080x1920, and the spec is `videos/<id>/spec.json`, and `python3 tools/dupe_check.py --strict` passes with the planned title and time added.

The browser upload tool carries at most 10 MB per call (the total across one batch of calls; a call that goes over uploads nothing). A 9 s Short at about 13 Mbps is 12 to 15 MB, so it goes up in parts and is stitched in the page.

1. Split: `split -b 4800000 -d videos/<id>/video.mp4 /tmp/chunks/<id>.part` and note the byte count (`wc -c`).
2. Navigate to `https://studio.youtube.com/channel/CH/videos/short`, wait 5 s, exec `js/studio_helpers.js`. It adds a hidden file input labelled "claude chunk input" and defines the helpers. Re-exec after any full navigation.
3. `find` the "claude chunk input", then `file_upload` the parts to it, two per call.
4. `await __openUpload()` opens Studio's upload dialog. `await __inject('<id>', <bytes>)` joins the parts into one file, checks the byte count, and hands it to Studio's own input. A wrong count is refused.
5. Title: `__sel('#title-textarea')`, then `key cmd+a` and `type` the title. Description: `__sel('#description-textarea')`, same. Hashtags go at the end of the description, never in the title.
6. Audience: "No, it's not made for kids" (radio `VIDEO_MADE_FOR_KIDS_NOT_MFK`).
7. Schedule: `await __toDate()`, type `Dec 14, 2026`, Return. `await __toTime()`, type `6:30 PM` (Eastern), Return.
8. `await __done()` returns `scheduled <date> <time> id x.x.x...`: the new YouTube id with dots between the characters (remove the dots). If it says `done?` the confirmation dialog was not seen: check the content list before doing anything else. Wait until the dialog no longer says "uploading" before `await __close()` or navigating, or the upload dies.

One or two videos per batch. Longer batches outlive the tool's timeout and carry on unseen.

**Check, per video.** On the content list the new row must show: the title, Scheduled, the intended time (`scheduledTimeSeconds`), and after processing `videoResolutions` up to 1080. Write the new YouTube id into `data/videos.csv`. Then README rule 12.

**Sounds.** Licensed tracks can only be added in the phone app. Everything uploaded from here uses our own synth audio.
