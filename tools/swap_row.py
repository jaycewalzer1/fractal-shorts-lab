"""Record a re-upload: the old row goes replaced_private, a copy takes the new youtube id and slot.

    .venv/bin/python tools/swap_row.py <old_id> <new_id> <youtube_id> "<YYYY-MM-DD HH:MM>" "<note>"
"""
import sys
import pandas as pd

old, new_id, yt, when, note = sys.argv[1:6]
SLOT = {"09:30": "Z1", "12:30": "X", "15:30": "Z2", "18:30": "Z3", "21:00": "Z4"}
d = pd.read_csv("data/videos.csv", dtype=str, keep_default_na=False)
assert new_id not in set(d.id), new_id + " exists"
i = d.index[d.id == old][0]
row = d.loc[i].copy()
d.at[i, "status"] = "replaced_private"
row["id"], row["youtube_id"], row["publish_pt"], row["slot"], row["status"] = new_id, yt, when, SLOT[when[11:]], "scheduled"
row["notes"] = (row["notes"] + "; " if row["notes"] else "") + note
pd.concat([d, row.to_frame().T], ignore_index=True).to_csv("data/videos.csv", index=False)
print(old, "->", new_id, yt, when)
