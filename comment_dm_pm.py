"""Project M: comment "Substack" -> ONE private DM with the article notes. Copy of comment_dm.py (CivilsAcademy).
Sends only when settings_pm.json has "send": true AND --send is given. Never prints usernames (public repo logs).
One DM per person, ever (dm_replied_pm.json keeps hashed names). Private replies work only within 7 days of the comment.
Local dry run:  python comment_dm_pm.py   with IG_DM_TOKEN set."""
import datetime as dt, hashlib, json, os, pathlib, re, sys, time
import requests

H = pathlib.Path(__file__).resolve().parent
c = json.load(open(H / "settings_pm.json", encoding="utf-8"))
TOK = os.environ["IG_DM_TOKEN"]
UID, B = c["ig_user_id"], "https://graph.facebook.com/v21.0"
LOG = H / "dm_replied_pm.json"
SEND = "--send" in sys.argv and c.get("send") is True
TRIGGER = re.compile(c["trigger"], re.I)
done = json.load(open(LOG, encoding="utf-8")) if LOG.exists() else {}
since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)
uh = lambda u: hashlib.sha1((u or "").lower().encode()).hexdigest()[:16]


def get(url, **p):
    r = requests.get(url, params={**p, "access_token": TOK}, timeout=60).json()
    if "error" in r:
        sys.exit("API error: " + r["error"].get("message", "")[:200])
    return r


me = get(f"{B}/{UID}", fields="username")["username"]
media = [m for m in get(f"{B}/{UID}/media", fields="id,timestamp,comments_count,caption", limit=50)["data"]
         if dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00")) >= since and TRIGGER.search(m.get("caption", ""))]
users = {v.get("user") for v in done.values()}
todo = []
for m in media:
    if not m.get("comments_count"):
        continue
    for cm in get(f"{B}/{m['id']}/comments", fields="id,text,username,timestamp", limit=100).get("data", []):
        if cm["id"] in done or cm.get("username") == me or not TRIGGER.search(cm.get("text", "")) or uh(cm.get("username")) in users:
            continue
        users.add(uh(cm.get("username")))
        todo.append(cm)
print(f"@{me}: {len(media)} matching posts in 7 days, {len(todo)} comments waiting, sending {'ON' if SEND else 'OFF'}")
for cm in todo if SEND else []:
    r = requests.post(f"{B}/{UID}/messages", json={"recipient": {"comment_id": cm["id"]}, "message": {"text": c["dm_text"]}},
                      params={"access_token": TOK}, timeout=60).json()
    if "error" in r:
        print("  FAILED:", r["error"].get("message", "")[:200])
        continue
    done[cm["id"]] = {"user": uh(cm.get("username")), "at": dt.datetime.now().isoformat(timespec="seconds")}
    json.dump(done, open(LOG, "w", encoding="utf-8"), indent=1)
    print("  sent 1")
    time.sleep(2)
