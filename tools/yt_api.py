"""Official YouTube Data API v3 & YouTube Analytics API v2 CLI (zero external dependencies).

Replaces Chrome DOM injection scripts (workflows/js/studio_helpers.js, queue_select.js,
studio_resched.js, studio_pull.js) with Google's sanctioned OAuth 2.0 REST endpoints so channel
operations never trigger YouTube Studio browser-automation telemetry or chunk-injection warnings.

One-time OAuth setup (2 minutes):
  1. In Google Cloud Console (https://console.cloud.google.com/), create/select a project and enable:
       - YouTube Data API v3
       - YouTube Analytics API
  2. Configure OAuth Consent Screen (External/Testing, add your channel's Google email as a Test User).
  3. Credentials -> Create Credentials -> OAuth client ID -> Application type: Desktop app.
  4. Download the JSON file to: ~/.config/fractal-shorts-lab/client_secret.json
  5. Authorize once:
       python3 tools/yt_api.py auth

Commands:
  python3 tools/yt_api.py auth
  python3 tools/yt_api.py pull
  python3 tools/yt_api.py reschedule <youtube_id> --when-pt "2026-12-10 15:30" [--title "..."]
  python3 tools/yt_api.py set-private <youtube_id> [<id2> ...] --reason "..."
  python3 tools/yt_api.py upload <mp4_path> --id <local_id> --title "..." --description "..." --when-pt "2026-12-10 15:30"
  python3 tools/yt_api.py apply-plan data/recovery_schedule.csv [--dry-run]
"""
import argparse, base64, csv, datetime as dt, hashlib, http.server, json, os, re, secrets, sys, time
import urllib.error, urllib.parse, urllib.request, webbrowser, zoneinfo

CHANNEL_ID = "UCGhF_Cz9We0LlKhHhxwLzQA"
CONFIG_DIR = os.path.expanduser("~/.config/fractal-shorts-lab")
CLIENT_SECRET_PATH = os.environ.get("YT_CLIENT_SECRET", os.path.join(CONFIG_DIR, "client_secret.json"))
TOKEN_PATH = os.environ.get("YT_TOKEN_PATH", os.path.join(CONFIG_DIR, "token.json"))

SCOPES = [
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

PT = zoneinfo.ZoneInfo("America/Los_Angeles")
ET = zoneinfo.ZoneInfo("America/New_York")
UTC = dt.timezone.utc
FMT = "%Y-%m-%d %H:%M"


def _load_client_config(path=CLIENT_SECRET_PATH):
    if not os.path.exists(path):
        sys.exit(
            f"Missing OAuth client secret at {path}.\n"
            "Download a Google Cloud 'Desktop app' OAuth client JSON to that path, then run:\n"
            "  python3 tools/yt_api.py auth"
        )
    raw = json.load(open(path))
    cfg = raw.get("installed") or raw.get("web")
    if not cfg:
        sys.exit(f"Invalid client_secret.json format in {path} (expected 'installed' key).")
    return cfg


def _save_token(tok):
    os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
    tok["saved_at"] = int(time.time())
    with open(TOKEN_PATH, "w") as f:
        json.dump(tok, f, indent=2)
    os.chmod(TOKEN_PATH, 0o600)


def _post_form(url, data):
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def cmd_auth(args):
    cfg = _load_client_config(args.client_secret)
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    state = secrets.token_urlsafe(16)
    captured = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            captured["code"] = q.get("code", [None])[0]
            captured["state"] = q.get("state", [None])[0]
            captured["error"] = q.get("error", [None])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h2>fractal-shorts-lab authorized. You may close this tab.</h2>")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_port
    redirect_uri = f"http://127.0.0.1:{port}"
    auth_url = cfg["auth_uri"] + "?" + urllib.parse.urlencode({
        "client_id": cfg["client_id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    print("Opening browser for Google OAuth consent:\n", auth_url)
    webbrowser.open(auth_url)
    srv.handle_request()
    srv.server_close()
    if captured.get("error") or not captured.get("code") or captured.get("state") != state:
        sys.exit(f"OAuth authorization failed: {captured}")
    tok = _post_form(cfg["token_uri"], {
        "client_id": cfg["client_id"],
        "client_secret": cfg.get("client_secret", ""),
        "code": captured["code"],
        "code_verifier": verifier,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    })
    _save_token(tok)
    print(f"Saved OAuth token to {TOKEN_PATH}")


def access_token():
    if not os.path.exists(TOKEN_PATH):
        sys.exit(f"Not authenticated ({TOKEN_PATH} missing). Run: python3 tools/yt_api.py auth")
    tok = json.load(open(TOKEN_PATH))
    if time.time() < tok.get("saved_at", 0) + tok.get("expires_in", 3600) - 120:
        return tok["access_token"]
    if not tok.get("refresh_token"):
        sys.exit("OAuth token expired and has no refresh_token. Run: python3 tools/yt_api.py auth")
    cfg = _load_client_config()
    refreshed = _post_form(cfg["token_uri"], {
        "client_id": cfg["client_id"],
        "client_secret": cfg.get("client_secret", ""),
        "refresh_token": tok["refresh_token"],
        "grant_type": "refresh_token",
    })
    tok.update(refreshed)
    _save_token(tok)
    return tok["access_token"]


def api_json(method, url, params=None, body=None):
    if params:
        url = url + "?" + urllib.parse.urlencode(params, doseq=True)
    headers = {"Authorization": f"Bearer {access_token()}", "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        sys.exit(f"YouTube API HTTP {e.code} on {method} {url}:\n{err}")


def _iso_to_epoch(iso_str):
    if not iso_str:
        return ""
    d = dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    return str(int(d.timestamp()))


def _pt_to_iso_utc(when_pt):
    d = dt.datetime.strptime(when_pt, FMT).replace(tzinfo=PT).astimezone(UTC)
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso_duration_ms(dur):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", dur or "")
    if not m:
        return ""
    h, mn, s = int(m.group(1) or 0), int(m.group(2) or 0), float(m.group(3) or 0)
    return str(int(round((h * 3600 + mn * 60 + s) * 1000)))


def cmd_pull(args):
    now_iso = dt.datetime.now(UTC).isoformat().replace("+00:00", "Z")
    ch = api_json("GET", "https://www.googleapis.com/youtube/v3/channels",
                  {"part": "contentDetails", "id": CHANNEL_ID})
    items = ch.get("items", [])
    if not items:
        sys.exit(f"Channel {CHANNEL_ID} not accessible by current OAuth user.")
    uploads_pl = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

    vids = []
    page_tok = None
    while True:
        p = {"part": "contentDetails", "playlistId": uploads_pl, "maxResults": 50}
        if page_tok:
            p["pageToken"] = page_tok
        res = api_json("GET", "https://www.googleapis.com/youtube/v3/playlistItems", p)
        vids.extend(it["contentDetails"]["videoId"] for it in res.get("items", []))
        page_tok = res.get("nextPageToken")
        if not page_tok:
            break

    content_rows = []
    for i in range(0, len(vids), 50):
        batch = vids[i:i + 50]
        res = api_json("GET", "https://www.googleapis.com/youtube/v3/videos",
                       {"part": "snippet,status,contentDetails,statistics", "id": ",".join(batch)})
        for v in res.get("items", []):
            dur_ms = _parse_iso_duration_ms(v["contentDetails"].get("duration", ""))
            if dur_ms and int(dur_ms) > 180000:
                continue  # skip long-form (>3 min)
            st = v["status"]
            sn = v["snippet"]
            stats = v.get("statistics", {})
            priv = st.get("privacyStatus", "private").upper()
            pub_at = st.get("publishAt")
            pub_s = _iso_to_epoch(sn.get("publishedAt")) if priv == "PUBLIC" else "0"
            sched_s = _iso_to_epoch(pub_at) if pub_at and priv != "PUBLIC" else ""
            content_rows.append("|".join([
                v["id"], priv, pub_s, sched_s, dur_ms,
                stats.get("viewCount", "0"), stats.get("likeCount", "0"), stats.get("commentCount", "0"),
                re.sub(r"\s+", " ", sn.get("title", "")).replace("|", "/")[:60],
            ]))

    end_d = dt.datetime.now(ET).date().isoformat()
    start_d = (dt.datetime.now(ET).date() - dt.timedelta(days=28)).isoformat()
    an = api_json("GET", "https://youtubeanalytics.googleapis.com/v2/reports", {
        "ids": f"channel=={CHANNEL_ID}",
        "startDate": start_d,
        "endDate": end_d,
        "metrics": "views,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,shares,comments,likes",
        "dimensions": "video",
        "sort": "-views",
        "maxResults": 200,
    })

    lines = [f"#pulled_at {now_iso}",
             "#perf id|EXTERNAL_VIEWS|AVERAGE_WATCH_TIME|AVERAGE_WATCH_PERCENTAGE|SUBSCRIBERS_NET_CHANGE|SHARINGS|COMMENTS"]
    stayed_lines = ["#stayed id|EXTERNAL_VIEWS|SHORTS_FEED_IMPRESSIONS_VTR|SHORTS_FEED_IMPRESSIONS|RATINGS_LIKES"]
    for row in an.get("rows", []):
        vid_id, views, avd, avp, sub_in, sub_out, shares, comments, likes = row
        net_sub = int(sub_in) - int(sub_out)
        lines.append(f"{vid_id}|{views}|{int(round(avd))}|{round(avp, 1)}|{net_sub}|{shares}|{comments}")
        stayed_lines.append(f"{vid_id}|{views}|||{likes}")

    lines.extend(stayed_lines)
    lines.append("#content id|privacy|published_s|scheduled_s|dur_ms|views|likes|comments|title")
    lines.extend(content_rows)

    stamp = dt.datetime.now(UTC).strftime("%Y-%m-%dT%H-%MZ")
    os.makedirs("data/pulls", exist_ok=True)
    out_path = f"data/pulls/{stamp}.txt"
    with open(out_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote {out_path} ({len(content_rows)} Shorts, {len(an.get('rows', []))} analytics rows)")


def _update_video(yid, when_pt=None, make_private=False, new_title=None, new_desc=None):
    res = api_json("GET", "https://www.googleapis.com/youtube/v3/videos",
                   {"part": "snippet,status", "id": yid})
    items = res.get("items", [])
    if not items:
        sys.exit(f"Video {yid} not found on channel.")
    v = items[0]
    sn, st = v["snippet"], v["status"]
    if st.get("privacyStatus") == "public":
        sys.exit(f"Refusing to modify already-PUBLIC video {yid} ('{sn.get('title')}').")

    sn_out = {
        "title": new_title if new_title is not None else sn["title"],
        "description": new_desc if new_desc is not None else sn.get("description", ""),
        "categoryId": sn.get("categoryId", "28"),
    }
    if "tags" in sn:
        sn_out["tags"] = sn["tags"]
    if "defaultLanguage" in sn:
        sn_out["defaultLanguage"] = sn["defaultLanguage"]

    st_out = {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": False,
    }
    if when_pt and not make_private:
        st_out["publishAt"] = _pt_to_iso_utc(when_pt)

    api_json("PUT", "https://www.googleapis.com/youtube/v3/videos",
             {"part": "snippet,status"}, {"id": yid, "snippet": sn_out, "status": st_out})
    return sn_out["title"], st_out.get("publishAt", "PRIVATE_UNSCHEDULED")


def cmd_reschedule(args):
    title, pub = _update_video(args.youtube_id, when_pt=args.when_pt, new_title=args.title, new_desc=args.description)
    print(f"Rescheduled {args.youtube_id} -> {pub} | '{title}'")


def _log_pulled(yid, title, was_et, reason):
    path = "data/pulled_from_queue.csv"
    exists = os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if not exists:
            w.writerow(["date", "youtube_id", "title", "was_scheduled_et", "reason", "action"])
        w.writerow([dt.date.today().isoformat(), yid, title, was_et, reason, "set private"])


def cmd_set_private(args):
    for yid in args.youtube_ids:
        title, _ = _update_video(yid, make_private=True)
        _log_pulled(yid, title, "", args.reason)
        print(f"Set PRIVATE (unscheduled): {yid} | '{title}'")


def cmd_upload(args):
    if not os.path.exists(args.mp4):
        sys.exit(f"Video file not found: {args.mp4}")
    if re.search(r"#\w+", args.title):
        sys.exit(f"Refusing title with hashtags: '{args.title}' (put hashtags at end of description).")

    # Mandatory pre-upload dupe_check gate (D1-D7 + perceptual dHash + hook_black_frac)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dupe_check as dc
    rows = dc.load()
    f0, hk, hb = dc.compute_video_dhash(args.mp4)
    rows.append(dict(
        id="CANDIDATE", our_id=args.id, t=dt.datetime.strptime(args.when_pt, FMT), title=args.title,
        queued=True, key=dc.key_of(args.title), tk=None, fam=dc.family(args.title),
        set_name="", palette="", views=0, dhash_f0=f0, dhash_hook=hk, hook_black=hb, is_new_gen=True,
    ))
    rows.sort(key=lambda r: r["t"])
    flags = [fl for fl in dc.check(rows) if args.id in fl or "CANDIDATE" in fl or "volume" in fl]
    if flags and not args.skip_gate:
        sys.exit("Refusing upload — dupe_check gate failed:\n  " + "\n  ".join(flags))

    size = os.path.getsize(args.mp4)
    meta = {
        "snippet": {
            "title": args.title,
            "description": args.description,
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": _pt_to_iso_utc(args.when_pt),
            "selfDeclaredMadeForKids": False,
        },
    }
    init_url = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
    init_body = json.dumps(meta).encode("utf-8")
    req = urllib.request.Request(init_url, data=init_body, method="POST", headers={
        "Authorization": f"Bearer {access_token()}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Length": str(size),
        "X-Upload-Content-Type": "video/mp4",
    })
    with urllib.request.urlopen(req, timeout=60) as resp:
        upload_url = resp.headers["Location"]

    with open(args.mp4, "rb") as vf:
        payload = vf.read()
    up_req = urllib.request.Request(upload_url, data=payload, method="PUT", headers={
        "Content-Length": str(size),
        "Content-Type": "video/mp4",
    })
    with urllib.request.urlopen(up_req, timeout=300) as resp:
        created = json.loads(resp.read().decode("utf-8"))
    new_yid = created["id"]
    print(f"Uploaded {args.id} -> https://www.youtube.com/shorts/{new_yid} scheduled {args.when_pt} PT")
    return new_yid


def cmd_apply_plan(args):
    rows = list(csv.DictReader(open(args.plan_csv)))
    print(f"{'DRY-RUN' if args.dry_run else 'APPLYING'} {len(rows)} operations from {args.plan_csv}:")
    for r in rows:
        act = r["action"]
        yid = r.get("youtube_id", "")
        lid = r.get("local_id", "")
        when_pt = r.get("new_when_pt", "")
        when_et = ""
        if when_pt:
            when_et = dt.datetime.strptime(when_pt, FMT).replace(tzinfo=PT).astimezone(ET).strftime(FMT + " ET")
        title = r.get("new_title") or r.get("title", "")
        reason = r.get("reason", "")
        if args.dry_run:
            print(f"  [{act:11s}] {lid or yid:12s} | {yid or '(new upload)':12s} | {when_et:19s} | {title[:48]} ({reason})")
            continue
        if act == "set_private":
            t, _ = _update_video(yid, make_private=True)
            _log_pulled(yid, t, r.get("old_when_et", ""), reason)
            print(f"  [set_private] {yid} '{t}'")
            time.sleep(1.2)
        elif act == "reschedule":
            nt = r["new_title"] if r.get("new_title") else None
            t, pub = _update_video(yid, when_pt=when_pt, new_title=nt)
            print(f"  [reschedule ] {yid} -> {pub} '{t}'")
            time.sleep(1.2)
        elif act == "upload":
            ns = argparse.Namespace(
                mp4=r["mp4_path"], id=lid, title=title,
                description=r.get("description", ""), when_pt=when_pt, skip_gate=False,
            )
            cmd_upload(ns)
            time.sleep(2.0)


def main():
    ap = argparse.ArgumentParser(description="Official YouTube Data & Analytics API CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_auth = sub.add_parser("auth")
    p_auth.add_argument("--client-secret", default=CLIENT_SECRET_PATH)
    p_auth.set_defaults(func=cmd_auth)

    p_pull = sub.add_parser("pull")
    p_pull.set_defaults(func=cmd_pull)

    p_res = sub.add_parser("reschedule")
    p_res.add_argument("youtube_id")
    p_res.add_argument("--when-pt", required=True)
    p_res.add_argument("--title")
    p_res.add_argument("--description")
    p_res.set_defaults(func=cmd_reschedule)

    p_priv = sub.add_parser("set-private")
    p_priv.add_argument("youtube_ids", nargs="+")
    p_priv.add_argument("--reason", default="queue cleanup")
    p_priv.set_defaults(func=cmd_set_private)

    p_up = sub.add_parser("upload")
    p_up.add_argument("mp4")
    p_up.add_argument("--id", required=True)
    p_up.add_argument("--title", required=True)
    p_up.add_argument("--description", default="")
    p_up.add_argument("--when-pt", required=True)
    p_up.add_argument("--skip-gate", action="store_true")
    p_up.set_defaults(func=cmd_upload)

    p_plan = sub.add_parser("apply-plan")
    p_plan.add_argument("plan_csv")
    p_plan.add_argument("--dry-run", action="store_true")
    p_plan.set_defaults(func=cmd_apply_plan)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
