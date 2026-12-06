# 05. Edit title, description, hashtags (queued videos only)

Public videos are not edited without Jayce's yes.

Page: `https://studio.youtube.com/video/<ID>/edit`, wait 5 s.

1. Confirm the video: `location.pathname.split('/')[2]` is the id, and `document.querySelector('#title-textarea #textbox').innerText` is the title you expect.
2. Title: focus `#title-textarea #textbox` with a script (`el.focus()`), then `key cmd+a`, `type` the new title.
3. Description: same with `#description-textarea #textbox`. Hashtags at the end, four of them, none in the title.
4. Click **Save** (`#save`). Wait 3 s.
5. Check: reload, read both boxes back, compare with what was typed.

Rules for the text (`OPTIMAL.md`): plain title with a number and a time; one line of description restating it; one comment ask, rotated; `#mandelbrot #fractal #math #shorts` or the family's equivalent. A title must not match any title in `videos/INDEX.md`: run `python3 tools/dupe_check.py --strict` after a pull.

Record the change in `data/videos.csv` (title, description, hashtags, cta) so the library and the model see what was actually posted.
