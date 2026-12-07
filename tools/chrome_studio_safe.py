"""Human-paced, velocity-guarded Chrome driver for YouTube Studio via macOS AppleEvents.

Why this is safe for channel growth (unlike the Nov 27-30 Chrome swarms):
  1. Real Chrome session via AppleEvents (zero Playwright/Selenium/CDP `navigator.webdriver` flags).
  2. Hard 24-hour velocity ledger (`~/.config/fractal-shorts-lab/chrome_velocity.json`):
       - Max 3 uploads per rolling 24 hours (prevents hitting Studio's ~27/day upload wall).
       - Max 40 visibility/schedule edits per rolling 24 hours.
       - Zero permanent deletions (never touches 'Delete forever'; only sets 'Private').
  3. Randomized human delays (5.5-9.5s between edits, 14-22s between uploads) — no 300ms bulk loops.
  4. Mandatory `dupe_check` pre-flight (`dHash` perceptual frame deduplication, `hook_black_frac <= 0.18`,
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
MAX_EDITS_24H = 40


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


def human_sleep(lo=5.5, hi=9.5):
    time.sleep(random.uniform(lo, hi))


# ---------------------------- AppleScript bridge ----------------------------
def osa(script):
    p = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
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
    """Find an existing studio.youtube.com tab or create one in the front window; optionally navigate."""
    target = url or f"https://studio.youtube.com/channel/{CHANNEL_ID}/videos/short"
    script = f'''
    tell application "Google Chrome"
      if (count of windows) is 0 then make new window
      repeat with w from 1 to count of windows
        repeat with t from 1 to count of tabs of window w
          if URL of tab t of window w contains "studio.youtube.com" then
            if "{url or ''}" is not "" then set URL of tab t of window w to "{target}"
            return (w as string) & ":" & (t as string)
          end if
        end repeat
      end repeat
      set newTab to make new tab at end of tabs of window 1 with properties {{URL:"{target}"}}
      return "1:" & ((count of tabs of window 1) as string)
    end tell
    '''
    wt = osa(script)
    w, t = [int(x) for x in wt.split(":")]
    return w, t


def nav_tab(w, t, url, wait_s=6.5):
    osa(f'tell application "Google Chrome" to set URL of tab {t} of window {w} to "{url}"')
    time.sleep(wait_s + random.uniform(0.4, 1.6))


def exec_js(w, t, js_code):
    b64 = base64.b64encode(js_code.encode("utf-8")).decode("ascii")
    wrapper = f'eval(decodeURIComponent(escape(atob("{b64}"))))'
    script = f'tell application "Google Chrome" to execute tab {t} of window {w} javascript {json.dumps(wrapper)}'
    return osa(script)


def poll_async_js(w, t, async_iife_js, timeout_s=45):
    """Run an async JS expression by storing its result in window.__fsl_async_res and polling."""
    key = f"__fsl_res_{random.randint(10000, 99999)}"
    setup = f"""
    (() => {{
      window.{key} = {{ done: false, val: null, err: null }};
      Promise.resolve(({async_iife_js})())
        .then(v => {{ window.{key} = {{ done: true, val: v, err: null }}; }})
        .catch(e => {{ window.{key} = {{ done: true, val: null, err: String(e) }}; }});
      return 'started';
    }})()
    """
    exec_js(w, t, setup)
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        time.sleep(0.8)
        raw = exec_js(w, t, f"JSON.stringify(window.{key} || {{}})")
        st = json.loads(raw or "{}")
        if st.get("done"):
            exec_js(w, t, f"delete window.{key}; 'ok'")
            if st.get("err"):
                raise RuntimeError(f"Studio JS error: {st['err']}")
            return st.get("val")
    raise TimeoutError(f"Timed out after {timeout_s}s waiting for Studio async action.")


# ---------------------------- Commands ----------------------------
def cmd_check(args):
    w, t = ensure_studio_tab(f"https://studio.youtube.com/channel/{CHANNEL_ID}")
    time.sleep(5.0)
    info = exec_js(w, t, "JSON.stringify({url: location.href, title: document.title})")
    u24, e24 = _vel_counts()
    print(f"Chrome Studio connection OK (window {w}, tab {t}): {info}")
    print(f"Rolling 24h velocity: {u24}/{MAX_UPLOADS_24H} uploads, {e24}/{MAX_EDITS_24H} edits")


def cmd_pull(args):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pull_js = open(os.path.join(root, "workflows", "js", "studio_pull.js")).read()
    w, t = ensure_studio_tab()

    url_a = (
        f"https://studio.youtube.com/channel/{CHANNEL_ID}/analytics/tab-content/period-default/explore"
        f"?entity_type=CHANNEL&entity_id={CHANNEL_ID}&time_period=4_weeks&explore_type=TABLE_AND_CHART"
        "&metrics_computation_type=DELTA&metric=EXTERNAL_VIEWS&granularity=DAY"
        "&t_metrics=EXTERNAL_VIEWS&t_metrics=AVERAGE_WATCH_TIME&t_metrics=AVERAGE_WATCH_PERCENTAGE"
        "&t_metrics=SUBSCRIBERS_NET_CHANGE&t_metrics=SHARINGS&t_metrics=COMMENTS"
        "&dimension=VIDEO&o_column=EXTERNAL_VIEWS&o_direction=ANALYTICS_ORDER_DIRECTION_DESC"
    )
    url_b = (
        f"https://studio.youtube.com/channel/{CHANNEL_ID}/analytics/tab-content/period-default/explore"
        f"?entity_type=CHANNEL&entity_id={CHANNEL_ID}&time_period=4_weeks&explore_type=TABLE_AND_CHART"
        "&metrics_computation_type=DELTA&metric=EXTERNAL_VIEWS&granularity=DAY"
        "&t_metrics=EXTERNAL_VIEWS&t_metrics=SHORTS_FEED_IMPRESSIONS_VTR"
        "&t_metrics=SHORTS_FEED_IMPRESSIONS&t_metrics=RATINGS_LIKES"
        "&dimension=VIDEO&o_column=EXTERNAL_VIEWS&o_direction=ANALYTICS_ORDER_DIRECTION_DESC"
    )
    url_c = f"https://studio.youtube.com/channel/{CHANNEL_ID}/videos/short"

    nav_tab(w, t, url_a, wait_s=7.0)
    exec_js(w, t, pull_js + "; __fslClear();")
    r1 = poll_async_js(w, t, "() => window.__fslGrab('perf')")
    print("Grabbed:", r1)
    human_sleep(3.5, 5.5)

    nav_tab(w, t, url_b, wait_s=7.0)
    exec_js(w, t, pull_js)
    r2 = poll_async_js(w, t, "() => window.__fslGrab('stayed')")
    print("Grabbed:", r2)
    human_sleep(3.5, 5.5)

    nav_tab(w, t, url_c, wait_s=6.0)
    exec_js(w, t, pull_js)
    r3 = poll_async_js(w, t, "() => window.__fslGrab('content')", timeout_s=60)
    print("Grabbed:", r3)

    txt = exec_js(w, t, "window.__fslText()")
    stamp = dt.datetime.now(UTC).strftime("%Y-%m-%dT%H-%MZ")
    out_p = os.path.join(root, "data", "pulls", f"{stamp}.txt")
    os.makedirs(os.path.dirname(out_p), exist_ok=True)
    open(out_p, "w").write(txt + "\n")
    print("Saved pull:", out_p)


def _set_input_value_js(selector_expr, text_val):
    """Set value on a Polymer/Lit input or contenteditable cleanly with input/change events."""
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
        el.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }}));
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
        return 'set_ce:' + el.innerText.trim();
      }}
    }})()
    """


def studio_set_private_one(w, t, yid):
    _, e24 = _vel_counts()
    if e24 >= MAX_EDITS_24H:
        raise RuntimeError(f"Reached safe 24h edit limit ({MAX_EDITS_24H}). Pausing remaining edits until tomorrow.")
    nav_tab(w, t, f"https://studio.youtube.com/video/{yid}/edit", wait_s=6.5)
    js = """
    async () => {
      const vis = el => el && el.offsetParent !== null;
      const w = ms => new Promise(r => setTimeout(r, ms));
      for (let i = 0; i < 20 && !document.querySelector('#title-textarea #textbox'); i++) await w(400);
      const b = [...document.querySelectorAll('button, ytcp-icon-button')].find(
        x => vis(x) && /Edit video visibility status/.test(x.getAttribute('aria-label') || '')
      );
      if (!b) return 'ERR:no_vis_btn';
      b.scrollIntoView({ block: 'center' }); b.click(); await w(1400);
      // Expand 'Save or publish' container if collapsed on a currently scheduled video
      const firstExpand = [...document.querySelectorAll('#first-container-expand-button, tp-yt-paper-radio-button[name="FIRST_CONTAINER"]')].find(vis);
      if (firstExpand) { firstExpand.click(); await w(900); }
      const priv = [...document.querySelectorAll('tp-yt-paper-radio-button[name="PRIVATE"]')].find(vis);
      if (!priv) return 'ERR:no_private_radio';
      priv.click(); await w(900);
      const done = [...document.querySelectorAll('ytcp-button, button')].find(x => vis(x) && x.innerText.trim() === 'Done');
      if (!done) return 'ERR:no_done';
      done.click(); await w(1100);
      const save = [...document.querySelectorAll('ytcp-button#save, #save')].find(vis);
      if (save && save.getAttribute('aria-disabled') !== 'true') {
        save.click();
        for (let i = 0; i < 24; i++) {
          await w(500);
          if ([...document.querySelectorAll('tp-yt-paper-toast, ytcp-toast-manager')].some(x => /Changes saved/.test(x.innerText))) {
            return 'OK:saved_private';
          }
        }
        return 'OK:clicked_save';
      }
      return 'OK:already_private';
    }
    """
    res = poll_async_js(w, t, js, timeout_s=35)
    if str(res).startswith("ERR:"):
        raise RuntimeError(f"set-private failed on {yid}: {res}")
    _record_vel("edits")
    return res


def studio_reschedule_one(w, t, yid, when_pt, new_title=None):
    _, e24 = _vel_counts()
    if e24 >= MAX_EDITS_24H:
        raise RuntimeError(f"Reached safe 24h edit limit ({MAX_EDITS_24H}). Pausing remaining edits until tomorrow.")
    dt_et = dt.datetime.strptime(when_pt, FMT).replace(tzinfo=PT).astimezone(ET)
    date_str = dt_et.strftime("%b %-d, %Y")     # e.g. "Dec 9, 2026"
    time_str = dt_et.strftime("%-I:%M %p")      # e.g. "6:30 PM"

    nav_tab(w, t, f"https://studio.youtube.com/video/{yid}/edit", wait_s=6.5)
    if new_title:
        if re.search(r"#\w+", new_title):
            raise ValueError(f"Title cannot contain hashtags: {new_title}")
        exec_js(w, t, _set_input_value_js("document.querySelector('#title-textarea #textbox')", new_title))
        time.sleep(1.0)

    open_js = """
    async () => {
      const vis = el => el && el.offsetParent !== null;
      const w = ms => new Promise(r => setTimeout(r, ms));
      for (let i = 0; i < 20 && !document.querySelector('#title-textarea #textbox'); i++) await w(400);
      const b = [...document.querySelectorAll('button, ytcp-icon-button')].find(
        x => vis(x) && /Edit video visibility status/.test(x.getAttribute('aria-label') || '')
      );
      if (!b) return 'ERR:no_vis_btn';
      b.scrollIntoView({ block: 'center' }); b.click(); await w(1400);
      const schedExpand = [...document.querySelectorAll('#second-container-expand-button')].find(vis);
      if (schedExpand) { schedExpand.click(); await w(1000); }
      const dtTrig = [...document.querySelectorAll('#datepicker-trigger')].find(vis);
      if (!dtTrig) return 'ERR:no_datepicker_trigger';
      dtTrig.click(); await w(1000);
      return 'OK:opened';
    }
    """
    r_open = poll_async_js(w, t, open_js, timeout_s=25)
    if str(r_open).startswith("ERR:"):
        raise RuntimeError(f"reschedule open failed on {yid}: {r_open}")

    exec_js(w, t, _set_input_value_js("[...document.querySelectorAll('ytcp-date-picker input')].find(x => x && x.offsetParent !== null)", date_str))
    time.sleep(1.1)
    exec_js(w, t, _set_input_value_js("[...document.querySelectorAll('ytcp-datetime-picker input, #time-of-day-container input')].find(x => x && x.offsetParent !== null)", time_str))
    time.sleep(1.1)

    save_js = f"""
    async () => {{
      const vis = el => el && el.offsetParent !== null;
      const w = ms => new Promise(r => setTimeout(r, ms));
      const done = [...document.querySelectorAll('ytcp-button, button')].find(x => vis(x) && x.innerText.trim() === 'Done');
      if (!done) return 'ERR:no_done';
      done.click(); await w(1200);
      const s = [...document.querySelectorAll('ytcp-button#save, #save')].find(vis);
      if (!s) return 'ERR:no_save';
      if (s.getAttribute('aria-disabled') === 'true') return 'OK:unchanged';
      s.click();
      for (let i = 0; i < 24; i++) {{
        await w(500);
        if ([...document.querySelectorAll('tp-yt-paper-toast, ytcp-toast-manager')].some(x => /Changes saved/.test(x.innerText))) {{
          return 'OK:saved ' + {json.dumps(date_str + ' ' + time_str + ' ET')};
        }}
      }}
      return 'OK:save_clicked';
    }}
    """
    r_save = poll_async_js(w, t, save_js, timeout_s=30)
    if str(r_save).startswith("ERR:"):
        raise RuntimeError(f"reschedule save failed on {yid}: {r_save}")
    _record_vel("edits")
    return r_save


def studio_upload_one(w, t, mp4_path, local_id, title, description, when_pt):
    u24, _ = _vel_counts()
    if u24 >= MAX_UPLOADS_24H:
        raise RuntimeError(f"Reached safe 24h upload cap ({MAX_UPLOADS_24H}/24h). Queue remaining uploads for tomorrow.")
    if not os.path.exists(mp4_path):
        raise FileNotFoundError(mp4_path)
    if re.search(r"#\w+", title):
        raise ValueError(f"Title cannot contain hashtags: {title}")

    # Mandatory pre-flight dupe_check
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dupe_check as dc
    rows = dc.load()
    f0, hk, hb = dc.compute_video_dhash(mp4_path)
    rows.append(dict(
        id="CANDIDATE", our_id=local_id, t=dt.datetime.strptime(when_pt, FMT), title=title,
        queued=True, key=dc.key_of(title), tk=None, fam=dc.family(title),
        set_name="", palette="", views=0, dhash_f0=f0, dhash_hook=hk, hook_black=hb, is_new_gen=True,
    ))
    rows.sort(key=lambda r: r["t"])
    flags = [fl for fl in dc.check(rows) if local_id in fl or "CANDIDATE" in fl]
    if flags:
        raise RuntimeError("Pre-upload dupe_check failed:\n  " + "\n  ".join(flags))

    dt_et = dt.datetime.strptime(when_pt, FMT).replace(tzinfo=PT).astimezone(ET)
    date_str = dt_et.strftime("%b %-d, %Y")
    time_str = dt_et.strftime("%-I:%M %p")

    nav_tab(w, t, f"https://studio.youtube.com/channel/{CHANNEL_ID}/videos/short", wait_s=6.5)

    # Open Create -> Upload videos dialog
    r_dlg = poll_async_js(w, t, """
    async () => {
      const vis = el => el && el.offsetParent !== null;
      const w = ms => new Promise(r => setTimeout(r, ms));
      const c = [...document.querySelectorAll('button[aria-label="Create"], .ytcpAppHeaderCreateIcon button, #create-icon')].find(vis);
      if (!c) return 'ERR:no_create';
      c.click(); await w(1000);
      const it = [...document.querySelectorAll('tp-yt-paper-item, [role=menuitem], [role=option]')].find(x => vis(x) && /Upload videos/.test(x.innerText));
      if (!it) return 'ERR:no_upload_menu';
      it.click(); await w(2200);
      return 'OK:dialog_open';
    }
    """)
    if str(r_dlg).startswith("ERR:"):
        raise RuntimeError(f"Could not open upload dialog: {r_dlg}")

    # Stream local bytes in 3 MB base64 slices over local AppleEvents into one File object
    raw_bytes = open(mp4_path, "rb").read()
    exec_js(w, t, "window.__fsl_b64 = []; 'ok'")
    chunk_sz = 3 * 1024 * 1024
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
    time.sleep(5.0)

    # Set title, description, Not Made For Kids, and navigate to Visibility -> Schedule
    exec_js(w, t, _set_input_value_js("document.querySelector('ytcp-uploads-dialog #title-textarea #textbox')", title))
    time.sleep(1.2)
    exec_js(w, t, _set_input_value_js("document.querySelector('ytcp-uploads-dialog #description-textarea #textbox')", description))
    time.sleep(1.2)

    to_sched = poll_async_js(w, t, """
    async () => {
      const vis = el => el && el.offsetParent !== null;
      const w = ms => new Promise(r => setTimeout(r, ms));
      const d = document.querySelector('ytcp-uploads-dialog');
      for (let i = 0; i < 20 && !d.querySelector('tp-yt-paper-radio-button[name=VIDEO_MADE_FOR_KIDS_NOT_MFK]'); i++) await w(500);
      const nk = d.querySelector('tp-yt-paper-radio-button[name=VIDEO_MADE_FOR_KIDS_NOT_MFK]');
      if (nk) { nk.click(); await w(700); }
      for (let i = 0; i < 3; i++) {
        const n = [...d.querySelectorAll('#next-button')].find(vis);
        if (n) { n.click(); await w(1600); }
      }
      const ex = [...d.querySelectorAll('#second-container-expand-button')].find(vis);
      if (ex) { ex.click(); await w(1200); }
      const t = [...d.querySelectorAll('#datepicker-trigger')].find(vis);
      if (!t) return 'ERR:no_datepicker';
      t.click(); await w(1000);
      return 'OK:at_schedule';
    }
    """, timeout_s=45)
    if str(to_sched).startswith("ERR:"):
        raise RuntimeError(f"Upload wizard step failed: {to_sched}")

    exec_js(w, t, _set_input_value_js("[...document.querySelectorAll('ytcp-date-picker input')].find(x => x && x.offsetParent !== null)", date_str))
    time.sleep(1.2)
    exec_js(w, t, _set_input_value_js("[...document.querySelectorAll('#time-of-day-container input, ytcp-datetime-picker input')].find(x => x && x.offsetParent !== null)", time_str))
    time.sleep(1.5)

    finish = poll_async_js(w, t, """
    async () => {
      const vis = el => el && el.offsetParent !== null;
      const w = ms => new Promise(r => setTimeout(r, ms));
      const d = document.querySelector('ytcp-uploads-dialog');
      // Wait for upload bytes to finish transferring before clicking Schedule/Done
      for (let i = 0; i < 60; i++) {
        const prog = (d ? d.innerText : '');
        if (!/Uploading \d+%/.test(prog)) break;
        await w(1000);
      }
      const b = [...document.querySelectorAll('ytcp-uploads-dialog #done-button')].find(vis);
      if (!b) return 'ERR:no_done_btn';
      b.click(); await w(4500);
      const got = [...document.querySelectorAll('ytcp-button, button')].find(x => vis(x) && x.innerText.trim() === 'Got it');
      if (got) { got.click(); await w(2000); }
      const txt = document.body.innerText;
      const m = txt.match(/shorts\/([\w-]{11})/) || txt.match(/youtu\.be\/([\w-]{11})/);
      const closeBtn = [...document.querySelectorAll('ytcp-button, button')].find(x => vis(x) && x.innerText.trim() === 'Close');
      if (closeBtn) { closeBtn.click(); await w(1200); }
      return 'OK:' + (m ? m[1] : 'scheduled');
    }
    """, timeout_s=90)
    if str(finish).startswith("ERR:"):
        raise RuntimeError(f"Upload finalize failed: {finish}")
    _record_vel("uploads")
    return finish


def cmd_apply_recovery(args):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    plan_p = os.path.join(root, "data", "recovery_schedule.csv")
    rows = list(csv.DictReader(open(plan_p)))

    # Prioritize TODAY'S urgent items (Dec 7/8 cooldown blockers) first!
    urgent_ids = {"Td5tj26yL4o", "LhVMthI8hQE", "FhlQDjUrpZc", "aVLFKB4hanw", "sKg1zM6PaeQ", "dxV0tN6Wv68"}
    rows.sort(key=lambda r: (0 if r.get("youtube_id") in urgent_ids else 1, 0 if r["action"] != "upload" else 1))

    if args.dry_run:
        u24, e24 = _vel_counts()
        print(f"DRY-RUN ({len(rows)} actions; current 24h velocity: {u24}/{MAX_UPLOADS_24H} uploads, {e24}/{MAX_EDITS_24H} edits):")
        up_n = 0
        for r in rows:
            if r["action"] == "upload":
                up_n += 1
                tag = "UPLOAD NOW" if up_n <= args.max_uploads else "DEFER (daily cap)"
            else:
                tag = r["action"].upper()
            print(f"  [{tag:17s}] {r['local_id'] or r['youtube_id']:12s} | {r['new_when_pt'] or 'PRIVATE':16s} | {(r['new_title'] or r['title'])[:48]}")
        return

    w, t = ensure_studio_tab()
    uploads_done = 0
    for r in rows:
        act = r["action"]
        yid = r["youtube_id"]
        lid = r["local_id"]
        if act == "set_private":
            res = studio_set_private_one(w, t, yid)
            print(f"[set_private] {yid} '{r['title'][:44]}' -> {res}", flush=True)
            with open(os.path.join(root, "data", "pulled_from_queue.csv"), "a", newline="") as f:
                csv.writer(f).writerow([dt.date.today().isoformat(), yid, r["title"], r["old_when_et"], r["reason"], "set private"])
            human_sleep(5.5, 9.0)
        elif act == "reschedule":
            res = studio_reschedule_one(w, t, yid, r["new_when_pt"], r["new_title"] or None)
            print(f"[reschedule ] {lid or yid} ({yid}) -> {r['new_when_pt']} PT | {res}", flush=True)
            human_sleep(6.0, 9.5)
        elif act == "upload":
            if uploads_done >= args.max_uploads:
                print(f"[deferred   ] {lid} deferred to keep daily uploads <= {args.max_uploads}/session (run again tomorrow for next 2)")
                continue
            mp4_abs = os.path.join(root, r["mp4_path"])
            res = studio_upload_one(w, t, mp4_abs, lid, r["title"], r["description"], r["new_when_pt"])
            print(f"[uploaded   ] {lid} -> {r['new_when_pt']} PT | {res}", flush=True)
            uploads_done += 1
            human_sleep(14.0, 20.0)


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
