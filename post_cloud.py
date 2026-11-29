"""Cloud poster (GitHub Actions). Posts the NEXT reel in queue.csv when the pace allows, plus a Story of the same video.
Videos are already cropped and stored in Supabase Storage (public URL). Secrets come from env: IG_TOKEN, SUPABASE_KEY.
Everything else is in settings.json. Use --dry to only print, --force to ignore the pace gate (manual test run).
"""
import csv, json, os, sys, time, datetime, pathlib, zlib, requests
from datetime import timezone, timedelta

HERE = pathlib.Path(__file__).parent
S = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))
IST = timezone(timedelta(hours=5, minutes=30))   # India has no daylight saving
TOKEN, SKEY = os.environ["IG_TOKEN"], os.environ["SUPABASE_KEY"]
API, UID = S["api_base"], S["ig_user_id"]
BASE, BUCKET = S["supabase_url"].rstrip("/"), S["supabase_bucket"]
DRY, FORCE = "--dry" in sys.argv, "--force" in sys.argv
HDR = {"apikey": SKEY} if SKEY.startswith("sb_secret_") else {"Authorization": f"Bearer {SKEY}", "apikey": SKEY}
FIELDS = ["path", "caption", "status", "posted_at", "media_id"]


def log(m):
    print(f"{datetime.datetime.now(IST):%Y-%m-%d %H:%M:%S} {m}", flush=True)


def clean(e):  # never print the token
    return str(e).replace(TOKEN, "***").replace(SKEY, "***")[:300]


rows = list(csv.DictReader(open(HERE / "queue.csv", newline="", encoding="utf-8-sig")))
nxt = next((r for r in rows if not r["status"]), None)
if not nxt:
    log("Queue finished: nothing left to post."); sys.exit(0)

# ---- pace gate: runs every ~15 min, posts only when due (times are Indian time) ----
if not FORCE:
    ppd, ws, we = int(S["posts_per_day"]), int(S["window_start"]), int(S["window_end"])
    now = datetime.datetime.now(IST).replace(tzinfo=None)
    if not (ws <= now.hour < we): sys.exit(0)
    done = []
    for r in rows:
        if r["status"] == "posted":
            try: done.append(datetime.datetime.fromisoformat(r["posted_at"]))
            except ValueError: pass
    if len([d for d in done if d.date() == now.date()]) >= ppd: sys.exit(0)
    gap = (we - ws) * 60 / ppd
    if done and (now - max(done)).total_seconds() / 60 < gap * (0.85 + 0.3 * (zlib.crc32(str(max(done)).encode()) % 100) / 100):
        sys.exit(0)

left = sum(1 for r in rows if not r["status"])
log(f"Next: {nxt['path']} ({left} left) dry={DRY}")
if DRY:
    log("Caption would be:\n" + nxt["caption"]); sys.exit(0)

url = f"{BASE}/storage/v1/object/public/{BUCKET}/{nxt['path']}"


def save():
    with open(HERE / "queue.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)


def make_and_publish(data):
    r = requests.post(f"{API}/{UID}/media", data={**data, "video_url": url, "access_token": TOKEN}, timeout=120)
    r.raise_for_status(); cid = r.json()["id"]
    for _ in range(60):
        time.sleep(10)
        st = requests.get(f"{API}/{cid}", params={"fields": "status_code,status", "access_token": TOKEN}, timeout=60).json()
        if st.get("status_code") == "FINISHED": break
        if st.get("status_code") in ("ERROR", "EXPIRED"): raise RuntimeError(f"Processing failed: {st}")
    else:
        raise RuntimeError("Processing timed out")
    p = requests.post(f"{API}/{UID}/media_publish", data={"creation_id": cid, "access_token": TOKEN}, timeout=120)
    p.raise_for_status()
    return p.json()["id"]


failed = False
try:
    nxt["media_id"] = make_and_publish({"media_type": "REELS", "caption": nxt["caption"], "share_to_feed": "true"})
    nxt["status"] = "posted"; nxt["posted_at"] = datetime.datetime.now(IST).replace(tzinfo=None).isoformat(timespec="seconds")
    log(f"POSTED media_id={nxt['media_id']}")
    if S.get("post_story", True):
        try:
            log(f"STORY posted id={make_and_publish({'media_type': 'STORIES'})}")
        except Exception as se:
            log(f"STORY failed (reel is fine): {clean(se)}")
except Exception as e:
    failed = True
    nxt["status"] = "FAILED"; nxt["posted_at"] = clean(e)[:200]
    log(f"FAILED: {clean(e)}  (row marked FAILED; clear the status cell in queue.csv to retry)")
finally:
    save()
    try:
        requests.delete(f"{BASE}/storage/v1/object/{BUCKET}/{nxt['path']}", headers=HDR, timeout=60).raise_for_status()
    except Exception as ce:
        log(f"Storage cleanup failed: {clean(ce)}")
sys.exit(1 if failed else 0)
