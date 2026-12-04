"""Comment "UPSC" -> one private DM with the Telegram link (funnel Instagram -> Telegram, owner 4 Dec 2026).
Usage:  python comment_dm.py            (dry run: lists who WOULD get the DM, sends nothing)
        python comment_dm.py --send     (sends; needs instagram_manage_comments + instagram_manage_messages on the token)
Rules: ONE generic DM (owner decision), never per-chapter; each comment answered once (log dm_replied.json);
Instagram allows a private reply only within 7 days of the comment, so only posts/comments of the last 7 days are read.
Secrets: Agents/Instagram/ig_autopost/config.json (never printed). STATUS: sending TESTED 4 Dec 2026 (2 DMs to the owner's test account).
One DM per person, ever. Runs in the cloud inside the reel-poster GitHub robot (post.yml, every 15 min); copy in cloud/."""
import json, re, sys, time, pathlib, hashlib, datetime as dt, requests

H = pathlib.Path(__file__).resolve().parent
import os
if os.environ.get('IG_DM_TOKEN'):   # CLOUD (GitHub Actions, reel-poster repo): token from secret, rest from settings.json
    c = json.load(open(H / 'settings.json', encoding='utf-8'))
    TOK = os.environ['IG_DM_TOKEN']
else:                               # local PC
    CFG = pathlib.Path(r"D:\Editor\Claude Desktop\Agents\Instagram\ig_autopost\config.json")   # secrets live here since 4 Dec 2026 (owner); never copy back
    c = json.load(open(CFG, encoding='utf-8'))
    TOK = c['ig_token']
UID, B = c['ig_user_id'], 'https://graph.facebook.com/v21.0'
DM_TEXT = c.get('dm_text') or "DM TEXT NOT SET: add dm_text to ig_autopost/config.json after the owner approves the wording"
LOG = H / 'dm_replied.json'
SEND = '--send' in sys.argv
TRIGGER = re.compile(r'\bupsc\b', re.I)
done = json.load(open(LOG, encoding='utf-8')) if LOG.exists() else {}
since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)


def get(url, **p):
    r = requests.get(url, params={**p, 'access_token': TOK}, timeout=60).json()
    if 'error' in r:
        sys.exit('API error: ' + r['error'].get('message', '')[:200])
    return r


me = get(f'{B}/{UID}', fields='username')['username']
media = [m for m in get(f'{B}/{UID}/media', fields='id,timestamp,comments_count,permalink', limit=50)['data']
         if dt.datetime.fromisoformat(m['timestamp'].replace('+0000', '+00:00')) >= since]
todo = []
uh = lambda u: hashlib.sha1((u or '').lower().encode()).hexdigest()[:16]   # usernames stored hashed only
users_done = {v.get('user') for v in done.values()}   # one DM per person, ever (owner: one generic DM)
for m in media:
    if not m.get('comments_count'):
        continue
    for cm in get(f"{B}/{m['id']}/comments", fields='id,text,username,timestamp', limit=100).get('data', []):
        if cm['id'] in done or cm.get('username') == me or not TRIGGER.search(cm.get('text', '')):
            continue
        if uh(cm.get('username')) in users_done:
            done[cm['id']] = {'user': uh(cm.get('username')), 'at': 'skipped: already sent to this user'}
            continue
        users_done.add(uh(cm.get('username')))
        todo.append((m, cm))
print(f'{len(media)} posts in the last 7 days, {len(todo)} new "UPSC" comments to answer')
if 'NOT SET' in DM_TEXT and SEND:
    sys.exit('Refusing to send: dm_text is not set in ig_autopost/config.json')
for m, cm in todo:
    print(('SEND ' if SEND else 'WOULD SEND ') + f"to @{cm.get('username', '?')} (comment {cm['id']}) on {m['permalink']}")
    if not SEND:
        continue
    r = requests.post(f'{B}/{UID}/messages', json={'recipient': {'comment_id': cm['id']}, 'message': {'text': DM_TEXT}},
                      params={'access_token': TOK}, timeout=60).json()
    if 'error' in r:
        print('  FAILED:', r['error'].get('message', '')[:200])
        continue
    done[cm['id']] = {'user': uh(cm.get('username')), 'at': dt.datetime.now().isoformat(timespec='seconds')}
    json.dump(done, open(LOG, 'w', encoding='utf-8'), indent=1)
    time.sleep(2)
