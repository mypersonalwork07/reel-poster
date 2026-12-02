"""Telegram quiz poster (GitHub Actions, runs beside the Instagram poster, never changes it).
Posts each PYQ as a native Telegram QUIZ poll, in the SAME ORDER as Instagram: it follows ../queue.csv and posts a
question once its Instagram row is status=posted, so both platforms show the same question about the same time.
State = tg_state.json (own file; a Telegram failure never touches queue.csv). Secrets from env: TG_BOT_TOKEN, TG_CHAT_ID.
  --dry     print the next 3 posts (queue order, ignoring Instagram status) exactly as they will appear; sends nothing
  --force   ignore the Instagram gate: post the next unposted question now (test run)
  --queue F  read another copy of queue.csv (testing)
  --max N   posts per run (default 3, catch-up if Instagram got ahead)
"""
import csv, json, os, sys, time, pathlib, datetime, requests
from datetime import timezone, timedelta

HERE = pathlib.Path(__file__).parent
QUEUE = pathlib.Path(sys.argv[sys.argv.index("--queue") + 1]) if "--queue" in sys.argv else HERE.parent / "queue.csv"
IST = timezone(timedelta(hours=5, minutes=30))
DRY, FORCE = "--dry" in sys.argv, "--force" in sys.argv
MAXN = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 3
TOKEN, CHAT = os.environ.get("TG_BOT_TOKEN", ""), os.environ.get("TG_CHAT_ID", "")


def log(m): print(f"{datetime.datetime.now(IST):%Y-%m-%d %H:%M:%S} {m}", flush=True)
def clean(e): return str(e).replace(TOKEN, "***")[:300] if TOKEN else str(e)[:300]


Q = json.load(open(HERE / "questions.json", encoding="utf-8"))
sf = HERE / "tg_state.json"
state = json.load(open(sf, encoding="utf-8")) if sf.exists() else {"posted": {}, "failed": {}}
rows = list(csv.DictReader(open(QUEUE, newline="", encoding="utf-8-sig")))
todo = [r for r in rows if r["path"] in Q and r["path"] not in state["posted"] and r["path"] not in state["failed"]
        and r["status"] != "SKIPPED" and (DRY or FORCE or r["status"] == "posted")]
if DRY: todo = todo[:3]
if not todo:
    log("Nothing due (no Instagram-posted question waiting)."); sys.exit(0)


def show(path, q):
    print(f"--- {path}  ({'QUIZ poll'}) ---\nQ: {q['question']}")
    for i, o in enumerate(q["options"]):
        print(f"  {'(' + 'abcd'[i] + ')'} {o}{'   <== correct' if i == q['correct'] else ''}")
    print(f"After answering, viewers see: {q['explanation']}\n")


def send(q):
    for _ in range(4):
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPoll", json={
            "chat_id": CHAT, "question": q["question"], "options": q["options"], "type": "quiz",
            "correct_option_id": q["correct"], "explanation": q["explanation"], "is_anonymous": True}, timeout=60)
        j = r.json()
        if j.get("ok"): return j["result"]["message_id"]
        if r.status_code == 429: time.sleep(j.get("parameters", {}).get("retry_after", 5) + 1); continue
        raise RuntimeError(f"{r.status_code} {j.get('description')}")
    raise RuntimeError("rate limited")


if DRY:
    for r in todo: show(r["path"], Q[r["path"]])
    sys.exit(0)
if not TOKEN or not CHAT:
    log("TG_BOT_TOKEN / TG_CHAT_ID not set: nothing sent."); sys.exit(0)
for r in todo[:MAXN]:
    try:
        mid = send(Q[r["path"]])
        state["posted"][r["path"]] = {"message_id": mid, "at": datetime.datetime.now(IST).replace(tzinfo=None).isoformat(timespec="seconds")}
        log(f"POSTED {r['path']} message_id={mid}")
    except Exception as e:
        state["failed"][r["path"]] = clean(e)
        log(f"FAILED {r['path']}: {clean(e)} (remove it from tg_state.json 'failed' to retry)")
    json.dump(state, open(sf, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    time.sleep(2)
