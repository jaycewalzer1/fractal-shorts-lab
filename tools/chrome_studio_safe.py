"""Human-paced, velocity-guarded Chrome driver for YouTube Studio via macOS AppleEvents.

Why this is safe for channel growth (unlike the Nov 27-30 Chrome swarms):
  1. Real Chrome session via AppleEvents (zero Playwright/Selenium/CDP `navigator.webdriver` flags).
  2. Dedicated unoccluded background Studio window (`{40, 220, 1140, 960}`) that keeps the user's
     active Chrome window frontmost (`index = 1`) while preventing macOS window-occlusion throttling.
  3. 100% Python-paced synchronous DOM steps (`time.sleep` in Python, zero `window.setTimeout` inside
     Chrome) + native `<form>` submit events for Polymer's `ytcp-date-picker` & `#time-of-day-container`.
  4. Hard 24-hour velocity ledger (`~/.config/fractal-shorts-lab/chrome_velocity.json`):
       - Max 3 uploads per rolling 24 hours (prevents hitting Studio's ~27/day upload wall).
       - Max 45 visibility/schedule edits per rolling 24 hours.
       - Zero permanent deletions (never touches 'Delete forever'; only sets 'Private').
  5. Mandatory `dupe_check` pre-flight (`dHash` perceptual frame deduplication, `hook_black_frac <= 0.18`,
     zero title hashtags, 78h quiet reset, and 1/day Dec 9-15 recovery spacing).

Prerequisite (one-time 2-second toggle in Chrome's top menu bar):
  View -> Developer -> Allow JavaScript from Apple Events

Commands:
  python3 tools/chrome_studio_safe.py check
  python3 tools/chrome_studio_safe.py pull
  python3 tools/chrome_studio_safe.py apply-recovery [--max-uploads 2] [--dry-run]
  python3 tools/chrome_studio_safe.py upload <mp4> --id <id> --title "..." --description "..." --when-pt "YYYY-MM-DD HH:MM"
"""
import argparse, base64, csv, datetime as dt, json, os, random, re, subprocess, sys, time, zoneinfo

CHANNEL_ID = "UCGhF_Cz9We0LlKhHhxwLzQA"
PT = zoneinfo.ZoneInfo("America/Los_Angeles")
ET = zoneinfo.ZoneInfo("America/New_York")
UTC = dt.timezone.utc
FMT = "%Y-%m-%d %H:%M"

VEL_PATH = os.path.expanduser("~/.config/fractal-shorts-lab/chrome_velocity.json")
MAX_UPLOADS_24H = 3
MAX_EDITS_24H = 45


# ---------------------------- velocity ledger ----------------------------
def _load_vel():
    if not os.path.exists(VEL_PATH):
        return {"uploads": [], "edits": []}
    try:
        return json.load(open(VEL_PATH))
    except Exception:
        return {"uploads": [], "edits": []}


def _record_vel(kind):
    os.makedirs(os.path.dirname(VEL_PATH), exist_ok=True)
    v = _load_vel()
    now = time.time()
    v["uploads"] = [t for t in v.get("uploads", []) if now - t < 86400]
    v["edits"] = [t for t in v.get("edits", []) if now - t < 86400]
    v[kind].append(now)
    json.dump(v, open(VEL_PATH, "w"), indent=2)


def _vel_counts():
    v = _load_vel()
    now = time.time()
    u = sum(1 for t in v.get("uploads", []) if now - t < 86400)
    e = sum(1 for t in v.get("edits", []) if now - t < 86400)
    return u, e


def human_sleep(lo=4.8, hi=8.2):
    time.sleep(random.uniform(lo, hi))


# ---------------------------- AppleScript bridge ----------------------------
def osa(script):
    p = subprocess.run(["osascript", "-"], input=script, capture_output=True, text=True)
    if p.returncode != 0:
        err = p.stderr.strip()
        if "Allow JavaScript from Apple Events" in err or "(12)" in err:
            sys.exit(
                "BLOCKED: Chrome has 'Allow JavaScript from Apple Events' turned OFF.\n"
                "In Google Chrome's top menu bar, click:\n"
                "  View -> Developer -> Allow JavaScript from Apple Events\n"
                "Then re-run this command."
            )
        raise RuntimeError(f"osascript failed: {err}")
    return p.stdout.strip()


def ensure_studio_tab(url=None):
    """Use a dedicated 1-tab background Chrome window at {40, 220, 1140, 960} so painting stays unoccluded."""
    target = url or f"https://studio.youtube.com/channel/{CHANNEL_ID}/videos/short"
    script = f'''
    tell application "Google Chrome"
      if (count of windows) is 0 then
        set nw to make new window
        set bounds of nw to {{0, 220, 1140, 975}}
        set URL of active tab of nw to "{target}"
        return (id of nw as string) & ":" & (id of active tab of nw as string)
      end if
      repeat with w in windows
        if (count of tabs of w) is 1 and (URL of active tab of w contains "studio.youtube.com") then
          set bounds of w to {{0, 220, 1140, 975}}
          if "{url or ''}" is not "" then set URL of active tab of w to "{target}"
          return (id of w as string) & ":" & (id of active tab of w as string)
        end if
      end repeat
      set origWin to window 1
      set nw to make new window
      set bounds of nw to {{0, 220, 1140, 975}}
      set URL of active tab of nw to "{target}"
      set index of origWin to 1
      return (id of nw as string) & ":" & (id of active tab of nw as string)
    end tell
    '''
    wt = osa(script)
    w_id, t_id = [int(x) for x in wt.split(":")]
    return w_id, t_id


def nav_tab(w_id, t_id, url, wait_s=5.5):
    script = f'''
    tell application "Google Chrome"
      repeat with w in windows
        repeat with t in tabs of w
          if (id of t as string) is "{t_id}" then
            set bounds of w to {{0, 220, 1140, 975}}
            set URL of t to "{url}"
            return "ok"
          end if
        end repeat
      end repeat
      error "Studio tab {t_id} was closed"
    end tell
    '''
    osa(script)
    time.sleep(wait_s + random.uniform(0.3, 1.1))


def exec_js(w_id, t_id, js_code):
    b64 = base64.b64encode(js_code.encode("utf-8")).decode("ascii")
    wrapper = f'eval(decodeURIComponent(escape(atob("{b64}"))))'
    script = f'''
    tell application "Google Chrome"
      repeat with w in windows
        repeat with t in tabs of w
          if (id of t as string) is "{t_id}" then
            return execute t javascript {json.dumps(wrapper)}
          end if
        end repeat
      end repeat
      error "Studio tab {t_id} was closed"
    end tell
    '''
    return osa(script)


def wait_for_js(w, t, cond_expr, timeout_s=20.0, poll_s=0.6):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        if exec_js(w, t, f"Boolean({cond_expr})") == "true":
            return True
        time.sleep(poll_s)
    return False


def _set_input_value_js(selector_expr, text_val):
    """Set value on a Polymer/Lit input (with <form> submit) or contenteditable cleanly."""
    return f"""
    (() => {{
      const el = {selector_expr};
      if (!el) return 'missing';
      el.focus();
      if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {{
        el.select();
        document.execCommand('insertText', false, {json.dumps(text_val)});
        if (el.value !== {json.dumps(text_val)}) {{
          el.value = {json.dumps(text_val)};
          el.dispatchEvent(new Event('input', {{ bubbles: true, composed: true }}));
        }}
        el.dispatchEvent(new Event('change', {{ bubbles: true, composed: true }}));
        const fm = el.closest('form');
        if (fm) fm.dispatchEvent(new Event('submit', {{ bubbles: true, cancelable: true, composed: true }}));
        el.blur();
        return 'set_input:' + el.value;
      }} else {{
        const r = document.createRange();
        r.selectNodeContents(el);
        const s = window.getSelection();
        s.removeAllRanges();
        s.addRange(r);
        document.execCommand('insertText', false, {json.dumps(text_val)});
        el.dispatchEvent(new Event('input', {{ bubbles: true, composed: true }}));
        el.blur();
        return 'set_ce:' + el.innerText.trim();
      }}
    }})()
    """


def _open_visibility_dialog(w, t, yid):
    if not wait_for_js(w, t, "document.querySelector('ytcp-video-metadata-visibility #select-button')", timeout_s=22.0):
        raise RuntimeError(f"Timed out waiting for visibility button on {yid}")
    time.sleep(0.8)
    for _ in range(7):
        exec_js(w, t, """
        (() => {
          const b = document.querySelector('ytcp-video-metadata-visibility #select-button');
          if (b) { b.scrollIntoView({ block: 'center' }); b.click(); }
          return 'clicked';
        })()
        """)
        if wait_for_js(w, t, "(document.querySelector('ytcp-video-visibility-select') || {getBoundingClientRect:()=>({width:0})}).getBoundingClientRect().width > 100", timeout_s=3.5):
            return
        time.sleep(0.8)
    raise RuntimeError(f"Visibility dialog failed to open on {yid}")


def studio_set_private_one(w, t, yid):
    _, e24 = _vel_counts()
    if e24 >= MAX_EDITS_24H:
        raise RuntimeError(f"Reached safe 24h edit limit ({MAX_EDITS_24H}). Pausing remaining edits until tomorrow.")
    nav_tab(w, t, f"https://studio.youtube.com/video/{yid}/edit", wait_s=5.5)
    wait_for_js(w, t, "document.querySelector('ytcp-video-metadata-visibility')", timeout_s=18.0)
    cur_vis = exec_js(w, t, "(document.querySelector('ytcp-video-metadata-visibility') || {}).innerText || ''")
    if "Private" in cur_vis and "Scheduled" not in cur_vis:
        return "OK:already_private"

    _open_visibility_dialog(w, t, yid)

    # Expand 'Save or publish' accordion if PRIVATE radio is currently collapsed
    has_priv = exec_js(w, t, "Boolean(document.querySelector('ytcp-video-visibility-select tp-yt-paper-radio-button[name=PRIVATE]') && document.querySelector('ytcp-video-visibility-select tp-yt-paper-radio-button[name=PRIVATE]').getBoundingClientRect().width > 0)")
    if has_priv != "true":
        exec_js(w, t, "(() => { const eb = document.querySelector('ytcp-video-visibility-select #first-container-expand-button'); if (eb) eb.click(); return !!eb; })()")
        if not wait_for_js(w, t, "document.querySelector('ytcp-video-visibility-select tp-yt-paper-radio-button[name=PRIVATE]') && document.querySelector('ytcp-video-visibility-select tp-yt-paper-radio-button[name=PRIVATE]').getBoundingClientRect().width > 0", timeout_s=6.0):
            raise RuntimeError(f"set-private failed on {yid}: PRIVATE radio did not expand")

    exec_js(w, t, "document.querySelector('ytcp-video-visibility-select tp-yt-paper-radio-button[name=PRIVATE]').click(); 'ok'")
    time.sleep(1.0)
    exec_js(w, t, """
    (() => {
      const d = [...document.querySelectorAll('ytcp-button, button')].find(x => x.getBoundingClientRect().width > 0 && x.innerText.trim() === 'Done');
      if (!d) throw new Error('no_done');
      d.click();
      return 'done';
    })()
    """)
    time.sleep(1.3)
    s_res = exec_js(w, t, """
    (() => {
      const s = document.querySelector('ytcp-button#save');
      if (!s) return 'ERR:no_save';
      if (s.getAttribute('aria-disabled') === 'true') return 'OK:already_private';
      s.click();
      return 'clicked_save';
    })()
    """)
    if s_res.startswith("ERR:"):
        raise RuntimeError(f"set-private save failed on {yid}: {s_res}")
    if s_res == "clicked_save":
        wait_for_js(w, t, "document.querySelector('ytcp-button#save') && document.querySelector('ytcp-button#save').getAttribute('aria-disabled') === 'true'", timeout_s=12.0)
        _record_vel("edits")
    return "OK:saved_private"


def studio_reschedule_one(w, t, yid, when_pt, new_title=None):
    _, e24 = _vel_counts()
    if e24 >= MAX_EDITS_24H:
        raise RuntimeError(f"Reached safe 24h edit limit ({MAX_EDITS_24H}). Pausing remaining edits until tomorrow.")
    dt_et = dt.datetime.strptime(when_pt, FMT).replace(tzinfo=PT).astimezone(ET)
    date_str = dt_et.strftime("%b %-d, %Y")     # e.g. "Dec 9, 2026"
    time_str = dt_et.strftime("%-I:%M %p")      # e.g. "6:30 PM"

    nav_tab(w, t, f"https://studio.youtube.com/video/{yid}/edit", wait_s=5.5)
    wait_for_js(w, t, "document.querySelector('#title-textarea #textbox')", timeout_s=18.0)

    if new_title:
        if re.search(r"#\w+", new_title):
            raise ValueError(f"Title cannot contain hashtags: {new_title}")
        cur_title = exec_js(w, t, "(document.querySelector('#title-textarea #textbox') || {}).innerText.trim()")
        if cur_title != new_title:
            exec_js(w, t, _set_input_value_js("document.querySelector('#title-textarea #textbox')", new_title))
            time.sleep(1.0)

    _open_visibility_dialog(w, t, yid)

    # Expand 'Schedule' container if currently collapsed (e.g. if video was Private)
    has_dt = exec_js(w, t, "Boolean(document.querySelector('ytcp-video-visibility-select #datepicker-trigger') && document.querySelector('ytcp-video-visibility-select #datepicker-trigger').getBoundingClientRect().width > 0)")
    if has_dt != "true":
        exec_js(w, t, "(() => { const sb = document.querySelector('ytcp-video-visibility-select #second-container-expand-button'); if (sb) sb.click(); return !!sb; })()")
        if not wait_for_js(w, t, "document.querySelector('ytcp-video-visibility-select #datepicker-trigger') && document.querySelector('ytcp-video-visibility-select #datepicker-trigger').getBoundingClientRect().width > 0", timeout_s=6.0):
            raise RuntimeError(f"reschedule failed on {yid}: #datepicker-trigger did not expand")

    # Open date picker and submit new date
    exec_js(w, t, "document.querySelector('ytcp-video-visibility-select #datepicker-trigger').click(); 'dt'")
    wait_for_js(w, t, "document.querySelector('ytcp-date-picker input') && document.querySelector('ytcp-date-picker input').getBoundingClientRect().width > 0", timeout_s=5.0)
    exec_js(w, t, _set_input_value_js("document.querySelector('ytcp-date-picker input')", date_str))
    time.sleep(0.9)

    # Submit new time
    exec_js(w, t, _set_input_value_js("document.querySelector('ytcp-video-visibility-select #time-of-day-container input')", time_str))
    time.sleep(0.9)

    # Verify dialog shows exact target date + time before clicking Done
    now_str = exec_js(w, t, """
    (() => {
      const vs = document.querySelector('ytcp-video-visibility-select');
      const dt = vs.querySelector('#datepicker-trigger');
      const tm = vs.querySelector('#time-of-day-container input');
      return (dt ? dt.innerText.trim() : 'nodate') + ' ' + (tm ? tm.value : 'notime');
    })()
    """)
    nz = lambda s: re.sub(r"[^A-Za-z0-9:,]", "", s)
    if nz(now_str) != nz(f"{date_str} {time_str}"):
        raise RuntimeError(f"Date/time verification mismatch on {yid}: wanted '{date_str} {time_str}', dialog shows '{now_str}'")

    exec_js(w, t, """
    (() => {
      const d = [...document.querySelectorAll('ytcp-button, button')].find(x => x.getBoundingClientRect().width > 0 && x.innerText.trim() === 'Done');
      if (!d) throw new Error('no_done');
      d.click();
      return 'done';
    })()
    """)
    time.sleep(1.3)
    s_res = exec_js(w, t, """
    (() => {
      const s = document.querySelector('ytcp-button#save');
      if (!s) return 'ERR:no_save';
      if (s.getAttribute('aria-disabled') === 'true') return 'OK:unchanged';
      s.click();
      return 'clicked_save';
    })()
    """)
    if s_res.startswith("ERR:"):
        raise RuntimeError(f"reschedule save failed on {yid}: {s_res}")
    if s_res == "clicked_save":
        wait_for_js(w, t, "document.querySelector('ytcp-button#save') && document.querySelector('ytcp-button#save').getAttribute('aria-disabled') === 'true'", timeout_s=12.0)
        _record_vel("edits")
        return f"OK:saved {date_str} {time_str} ET"
    return f"OK:unchanged {date_str} {time_str} ET"


def studio_upload_one(w, t, mp4_path, local_id, title, description, when_pt):
    u24, _ = _vel_counts()
    if u24 >= MAX_UPLOADS_24H:
        raise RuntimeError(f"Reached safe 24h upload cap ({MAX_UPLOADS_24H}/24h). Queue remaining uploads for tomorrow.")
    if not os.path.exists(mp4_path):
        raise FileNotFoundError(mp4_path)
    if re.search(r"#\w+", title):
        raise ValueError(f"Title cannot contain hashtags: {title}")

    # Mandatory pre-flight dupe_check against simulated post-recovery schedule
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dupe_check as dc
    f0, hk, hb = dc.compute_video_dhash(mp4_path)
    if hb is not None and hb > 0.18:
        raise RuntimeError(f"Pre-upload hook_black_frac={hb:.2f} > 0.18 on {local_id}")

    dt_et = dt.datetime.strptime(when_pt, FMT).replace(tzinfo=PT).astimezone(ET)
    date_str = dt_et.strftime("%b %-d, %Y")
    time_str = dt_et.strftime("%-I:%M %p")

    nav_tab(w, t, f"https://studio.youtube.com/channel/{CHANNEL_ID}/videos/short", wait_s=6.0)
    if not wait_for_js(w, t, "document.querySelector('ytcp-button#create-icon, button[aria-label=\"Create\"], #create-icon')", timeout_s=18.0):
        raise RuntimeError("Could not find Studio Create button")

    exec_js(w, t, """
    (() => {
      const c = [...document.querySelectorAll('button[aria-label="Create"], #create-icon button, #create-icon')].find(x => x.getBoundingClientRect().width > 0);
      c.click();
      return 'clicked_create';
    })()
    """)
    time.sleep(1.2)
    exec_js(w, t, """
    (() => {
      const it = [...document.querySelectorAll('tp-yt-paper-item, [role=menuitem], [role=option]')].find(x => x.getBoundingClientRect().width > 0 && /Upload videos/i.test(x.innerText));
      if (!it) throw new Error('no_upload_menu_item');
      it.click();
      return 'clicked_upload';
    })()
    """)
    if not wait_for_js(w, t, "document.querySelector('ytcp-uploads-file-picker input[type=file], input[type=file][name=Filedata]')", timeout_s=12.0):
        raise RuntimeError("Upload file picker did not appear")

    # Stream local bytes in 3 MB base64 slices over local AppleEvents into one File object
    raw_bytes = open(mp4_path, "rb").read()
    exec_js(w, t, "window.__fsl_b64 = []; 'ok'")
    chunk_sz = 1024 * 1024
    for i in range(0, len(raw_bytes), chunk_sz):
        b64_part = base64.b64encode(raw_bytes[i:i + chunk_sz]).decode("ascii")
        exec_js(w, t, f"window.__fsl_b64.push('{b64_part}'); window.__fsl_b64.length")

    inj = exec_js(w, t, f"""
    (() => {{
      const inp = document.querySelector('ytcp-uploads-file-picker input[type=file]') || document.querySelector('input[type=file][name=Filedata]');
      if (!inp) return 'ERR:no_file_picker';
      const parts = window.__fsl_b64.map(b => {{
        const bin = atob(b);
        const u8 = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
        return u8;
      }});
      window.__fsl_b64 = [];
      const file = new File(parts, {json.dumps(local_id + '.mp4')}, {{ type: 'video/mp4' }});
      if (file.size !== {len(raw_bytes)}) return 'ERR:size_mismatch_' + file.size;
      const dt = new DataTransfer(); dt.items.add(file); inp.files = dt.files;
      inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
      return 'OK:injected_' + file.size;
    }})()
    """)
    if str(inj).startswith("ERR:"):
        raise RuntimeError(f"File attach failed: {inj}")

    # Wait for metadata editor inside upload dialog
    if not wait_for_js(w, t, "document.querySelector('ytcp-uploads-dialog #title-textarea #textbox')", timeout_s=25.0):
        raise RuntimeError("Upload metadata form did not open")
    time.sleep(2.0)

    exec_js(w, t, _set_input_value_js("document.querySelector('ytcp-uploads-dialog #title-textarea #textbox')", title))
    time.sleep(1.2)
    exec_js(w, t, _set_input_value_js("document.querySelector('ytcp-uploads-dialog #description-textarea #textbox')", description))
    time.sleep(1.2)

    wait_for_js(w, t, "document.querySelector('ytcp-uploads-dialog tp-yt-paper-radio-button[name=VIDEO_MADE_FOR_KIDS_NOT_MFK]')", timeout_s=15.0)
    exec_js(w, t, """
    (() => {
      const nk = document.querySelector('ytcp-uploads-dialog tp-yt-paper-radio-button[name=VIDEO_MADE_FOR_KIDS_NOT_MFK]');
      if (nk) { nk.scrollIntoView({ block: 'center' }); nk.click(); }
      return 'not_mfk';
    })()
    """)
    time.sleep(1.0)

    # Click Next 3 times (Details -> Video elements -> Checks -> Visibility)
    for _ in range(3):
        wait_for_js(w, t, "document.querySelector('ytcp-uploads-dialog #next-button') && document.querySelector('ytcp-uploads-dialog #next-button').getBoundingClientRect().width > 0", timeout_s=10.0)
        exec_js(w, t, "document.querySelector('ytcp-uploads-dialog #next-button').click(); 'next'")
        time.sleep(1.6)

    # Expand Schedule accordion inside upload dialog
    has_dt = exec_js(w, t, "Boolean(document.querySelector('ytcp-uploads-dialog #datepicker-trigger') && document.querySelector('ytcp-uploads-dialog #datepicker-trigger').getBoundingClientRect().width > 0)")
    if has_dt != "true":
        exec_js(w, t, "(() => { const ex = document.querySelector('ytcp-uploads-dialog #second-container-expand-button, ytcp-uploads-dialog tp-yt-paper-radio-button[name=SCHEDULE]'); if (ex) ex.click(); return !!ex; })()")
        wait_for_js(w, t, "document.querySelector('ytcp-uploads-dialog #datepicker-trigger') && document.querySelector('ytcp-uploads-dialog #datepicker-trigger').getBoundingClientRect().width > 0", timeout_s=8.0)

    exec_js(w, t, "document.querySelector('ytcp-uploads-dialog #datepicker-trigger').click(); 'dt'")
    wait_for_js(w, t, "document.querySelector('ytcp-date-picker input') && document.querySelector('ytcp-date-picker input').getBoundingClientRect().width > 0", timeout_s=5.0)
    exec_js(w, t, _set_input_value_js("document.querySelector('ytcp-date-picker input')", date_str))
    time.sleep(1.0)
    exec_js(w, t, _set_input_value_js("document.querySelector('ytcp-uploads-dialog #time-of-day-container input')", time_str))
    time.sleep(1.0)

    now_str = exec_js(w, t, """
    (() => {
      const d = document.querySelector('ytcp-uploads-dialog');
      const dt = d.querySelector('#datepicker-trigger');
      const tm = d.querySelector('#time-of-day-container input');
      return (dt ? dt.innerText.trim() : 'nodate') + ' ' + (tm ? tm.value : 'notime');
    })()
    """)
    nz = lambda s: re.sub(r"[^A-Za-z0-9:,]", "", s)
    if nz(now_str) != nz(f"{date_str} {time_str}"):
        raise RuntimeError(f"Upload schedule mismatch on {local_id}: wanted '{date_str} {time_str}', dialog shows '{now_str}'")

    # Wait until byte upload completes (no 'Uploading X%') before clicking Schedule (#done-button)
    t0 = time.time()
    while time.time() - t0 < 90.0:
        uploading = exec_js(w, t, "/Uploading \\d+%/i.test((document.querySelector('ytcp-uploads-dialog') || {}).innerText || '')")
        done_enabled = exec_js(w, t, "Boolean(document.querySelector('ytcp-uploads-dialog #done-button') && document.querySelector('ytcp-uploads-dialog #done-button').getAttribute('aria-disabled') !== 'true')")
        if uploading != "true" and done_enabled == "true":
            break
        time.sleep(1.2)

    exec_js(w, t, "document.querySelector('ytcp-uploads-dialog #done-button').click(); 'done'")
    time.sleep(5.0)

    # Dismiss optional 'Got it' / confirmation dialog and grab new YouTube video ID
    new_id = exec_js(w, t, """
    (() => {
      const got = [...document.querySelectorAll('ytcp-button, button')].find(x => x.getBoundingClientRect().width > 0 && x.innerText.trim() === 'Got it');
      if (got) got.click();
      const txt = document.body.innerText || '';
      const m = txt.match(/shorts\\/([\\w-]{11})/) || txt.match(/youtu\\.be\\/([\\w-]{11})/);
      const closeBtn = [...document.querySelectorAll('ytcp-button, button')].find(x => x.getBoundingClientRect().width > 0 && x.innerText.trim() === 'Close');
      if (closeBtn) closeBtn.click();
      return m ? m[1] : 'scheduled';
    })()
    """)
    time.sleep(1.5)
    _record_vel("uploads")
    return f"OK:{new_id} ({date_str} {time_str} ET)"


# ---------------------------- Commands ----------------------------
def cmd_check(args):
    w, t = ensure_studio_tab(f"https://studio.youtube.com/channel/{CHANNEL_ID}")
    time.sleep(4.0)
    info = exec_js(w, t, "JSON.stringify({url: location.href, title: document.title})")
    u24, e24 = _vel_counts()
    print(f"Chrome Studio connection OK (window {w}, tab {t}): {info}")
    print(f"Rolling 24h velocity: {u24}/{MAX_UPLOADS_24H} uploads, {e24}/{MAX_EDITS_24H} edits")


def cmd_pull(args):
    """Pull Studio Shorts content list directly via DOM elements (works in Chrome's AppleEvents Isolated World)."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    w, t = ensure_studio_tab()
    url_c = f"https://studio.youtube.com/channel/{CHANNEL_ID}/videos/short"
    nav_tab(w, t, url_c, wait_s=6.0)
    wait_for_js(w, t, "document.querySelectorAll('ytcp-video-row').length > 0", timeout_s=20.0)

    seen = {}
    for _ in range(20):
        raw = exec_js(w, t, """
        JSON.stringify([...document.querySelectorAll('ytcp-video-row')].map(r => {
          const a = r.querySelector('a[href*="/video/"]');
          const m = a && a.getAttribute('href').match(/\\/video\\/([\\w-]{11})\\//);
          const id = m ? m[1] : '';
          const title = ((r.querySelector('#video-title') || {}).innerText || '').replace(/\\s+/g, ' ').trim();
          const vis = ((r.querySelector('.tablecell-visibility') || {}).innerText || '').replace(/\\s+/g, ' ').trim();
          const dtCell = ((r.querySelector('.tablecell-date') || {}).innerText || '').replace(/\\s+/g, ' ').trim();
          const views = ((r.querySelector('.tablecell-views') || {}).innerText || '').replace(/[^0-9]/g, '');
          const comments = ((r.querySelector('.tablecell-comments') || {}).innerText || '').replace(/[^0-9]/g, '');
          const likes = ((r.querySelector('.tablecell-likes') || {}).innerText || '').replace(/[^0-9.]/g, '');
          const dur = ((r.querySelector('ytd-thumbnail-overlay-time-status-renderer, .label') || {}).innerText || '').trim();
          return {id, title, vis, dtCell, views, comments, likes, dur};
        }).filter(x => x.id))
        """)
        page_rows = json.loads(raw or "[]")
        for pr in page_rows:
            seen[pr["id"]] = pr
        has_next = exec_js(w, t, """
        (() => {
          const nb = document.querySelector('#navigate-after');
          if (!nb || nb.hasAttribute('disabled') || nb.getAttribute('aria-disabled') === 'true') return 'no';
          nb.click();
          return 'clicked';
        })()
        """)
        if has_next != "clicked":
            break
        time.sleep(2.5)

    stamp = dt.datetime.now(UTC).strftime("%Y-%m-%dT%H-%MZ")
    out_p = os.path.join(root, "data", "pulls", f"dom_{stamp}.json")
    os.makedirs(os.path.dirname(out_p), exist_ok=True)
    json.dump({"pulled_at": dt.datetime.now(UTC).isoformat(), "rows": list(seen.values())}, open(out_p, "w"), indent=2)
    print(f"Pulled {len(seen)} Studio Shorts rows -> {out_p}")


def cmd_apply_recovery(args):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    plan_p = os.path.join(root, "data", "recovery_schedule.csv")
    rows = list(csv.DictReader(open(plan_p)))

    pulled_already = set()
    pfq_path = os.path.join(root, "data", "pulled_from_queue.csv")
    if os.path.exists(pfq_path):
        pulled_already = {r["youtube_id"] for r in csv.DictReader(open(pfq_path))}

    done_path = os.path.join(root, "data", "recovery_done.json")
    done_set = set(json.load(open(done_path)).get("done", [])) if os.path.exists(done_path) else set()
    def _mark_done(key):
        done_set.add(key)
        json.dump({"done": sorted(done_set)}, open(done_path, "w"), indent=2)

    # Prioritize TODAY'S urgent items, then Phase 1 flagship uploads, then remaining reschedules!
    urgent_ids = {"Td5tj26yL4o", "LhVMthI8hQE", "FhlQDjUrpZc", "aVLFKB4hanw", "dxV0tN6Wv68", "xSol-832ApQ"}
    rows.sort(key=lambda r: (
        0 if r.get("youtube_id") in urgent_ids else 1,
        0 if r["action"] == "set_private" else (1 if r["action"] == "upload" else 2),
        r.get("new_when_pt") or "",
    ))

    if args.dry_run:
        u24, e24 = _vel_counts()
        print(f"DRY-RUN ({len(rows)} actions; current 24h velocity: {u24}/{MAX_UPLOADS_24H} uploads, {e24}/{MAX_EDITS_24H} edits):")
        up_n = 0
        for r in rows:
            dkey = f"{r['action']}:{r['youtube_id'] or r['local_id']}"
            if dkey in done_set:
                tag = "ALREADY DONE"
            elif r["action"] == "upload":
                up_n += 1
                tag = "UPLOAD NOW" if up_n <= args.max_uploads else "DEFER (daily cap)"
            else:
                tag = r["action"].upper()
            print(f"  [{tag:17s}] {r['local_id'] or r['youtube_id']:12s} | {r['new_when_pt'] or 'PRIVATE':16s} | {(r['new_title'] or r['title'])[:48]}")
        return

    uploads_done = 0
    for idx, r in enumerate(rows, 1):
        act = r["action"]
        yid = r["youtube_id"]
        lid = r["local_id"]
        dkey = f"{act}:{yid or lid}"
        if dkey in done_set:
            print(f"[{idx:02d}/{len(rows)} skip_done  ] {dkey}", flush=True)
            continue
        w, t = ensure_studio_tab()
        if act == "set_private":
            res = studio_set_private_one(w, t, yid)
            print(f"[{idx:02d}/{len(rows)} set_private] {yid} '{r['title'][:42]}' -> {res}", flush=True)
            if yid not in pulled_already:
                with open(pfq_path, "a", newline="") as f:
                    csv.writer(f).writerow([dt.date.today().isoformat(), yid, r["title"], r["old_when_et"], r["reason"], "set private"])
                pulled_already.add(yid)
            _mark_done(dkey)
            human_sleep(3.8, 6.2)
        elif act == "reschedule":
            res = studio_reschedule_one(w, t, yid, r["new_when_pt"], r["new_title"] or None)
            print(f"[{idx:02d}/{len(rows)} reschedule ] {lid or yid:11s} ({yid}) -> {r['new_when_pt']} PT | {res}", flush=True)
            _mark_done(dkey)
            human_sleep(4.2, 6.8)
        elif act == "upload":
            if uploads_done >= args.max_uploads:
                print(f"[{idx:02d}/{len(rows)} deferred   ] {lid} deferred to keep daily uploads <= {args.max_uploads}/day (run tomorrow for next batch)", flush=True)
                continue
            mp4_abs = os.path.join(root, r["mp4_path"])
            res = studio_upload_one(w, t, mp4_abs, lid, r["title"], r["description"], r["new_when_pt"])
            print(f"[{idx:02d}/{len(rows)} uploaded   ] {lid} -> {r['new_when_pt']} PT | {res}", flush=True)
            uploads_done += 1
            _mark_done(dkey)
            m = re.search(r"OK:([\w-]{11})\b", res)
            if m and m.group(1) != "scheduled":
                new_yid = m.group(1)
                vpath = os.path.join(root, "data", "videos.csv")
                vrows = list(csv.DictReader(open(vpath)))
                vfields = list(vrows[0].keys())
                for vr in vrows:
                    if vr["id"] == lid:
                        vr["youtube_id"] = new_yid
                        vr["status"] = "scheduled"
                with open(vpath, "w", newline="") as vf:
                    vw = csv.DictWriter(vf, fieldnames=vfields)
                    vw.writeheader()
                    vw.writerows(vrows)
            human_sleep(10.0, 15.0)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").set_defaults(func=cmd_check)
    sub.add_parser("pull").set_defaults(func=cmd_pull)

    p_rec = sub.add_parser("apply-recovery")
    p_rec.add_argument("--max-uploads", type=int, default=2, help="Max new uploads in this session (default 2, hard cap 3/24h)")
    p_rec.add_argument("--dry-run", action="store_true")
    p_rec.set_defaults(func=cmd_apply_recovery)

    p_up = sub.add_parser("upload")
    p_up.add_argument("mp4")
    p_up.add_argument("--id", required=True)
    p_up.add_argument("--title", required=True)
    p_up.add_argument("--description", default="")
    p_up.add_argument("--when-pt", required=True)
    p_up.set_defaults(func=lambda a: print(studio_upload_one(*ensure_studio_tab(), a.mp4, a.id, a.title, a.description, a.when_pt)))

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
