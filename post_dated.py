"""Posts the Reels in dated.csv at their fixed time (due_ist, Indian time). One per run, so a late run never posts a burst.
No Story. Secrets come from env: IG_TOKEN, SUPABASE_KEY. --dry only prints."""
import csv, json, os, sys, time, datetime, pathlib, requests
from datetime import timezone, timedelta

HERE = pathlib.Path(__file__).parent
S = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))
IST = timezone(timedelta(hours=5, minutes=30))
DRY = "--dry" in sys.argv
FIELDS = ["due_ist", "path", "caption", "status", "posted_at", "media_id"]
API, UID = S["api_base"], S["ig_user_id"]
BASE, BUCKET = S["supabase_url"].rstrip("/"), S["supabase_bucket"]

rows = list(csv.DictReader(open(HERE / "dated.csv", newline="", encoding="utf-8-sig")))
now = datetime.datetime.now(IST).replace(tzinfo=None)
due = sorted((r for r in rows if not r["status"] and datetime.datetime.fromisoformat(r["due_ist"]) <= now),
             key=lambda r: r["due_ist"])
if not due:
    print("Nothing dated is due."); sys.exit(0)
row = due[0]
print(f"Due {row['due_ist']}: {row['path']} dry={DRY}")
if DRY:
    print(row["caption"]); sys.exit(0)

TOKEN, SKEY = os.environ["IG_TOKEN"], os.environ["SUPABASE_KEY"]
HDR = {"apikey": SKEY} if SKEY.startswith("sb_secret_") else {"Authorization": f"Bearer {SKEY}", "apikey": SKEY}
clean = lambda e: str(e).replace(TOKEN, "***").replace(SKEY, "***")[:300]


def publish():
    url = f"{BASE}/storage/v1/object/public/{BUCKET}/{row['path']}"
    r = requests.post(f"{API}/{UID}/media", data={"media_type": "REELS", "caption": row["caption"], "share_to_feed": "true",
                                                  "video_url": url, "access_token": TOKEN}, timeout=120)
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
    row["media_id"] = publish()
    row["status"] = "posted"; row["posted_at"] = datetime.datetime.now(IST).replace(tzinfo=None).isoformat(timespec="seconds")
    print(f"POSTED media_id={row['media_id']}")
except Exception as e:
    failed = True
    row["status"] = "FAILED"; row["posted_at"] = clean(e)[:200]
    print(f"FAILED: {clean(e)}  (clear the status cell in dated.csv and retry)")
finally:
    with open(HERE / "dated.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
if not failed:   # keep the video when it failed, so it can be retried
    try:
        requests.delete(f"{BASE}/storage/v1/object/{BUCKET}/{row['path']}", headers=HDR, timeout=60).raise_for_status()
    except Exception as ce:
        print(f"Storage cleanup failed: {clean(ce)}")
sys.exit(1 if failed else 0)
