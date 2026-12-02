# Telegram quiz poster

Posts every PYQ question as a native Telegram **quiz poll** (tap an option, Telegram shows right/wrong + a short explanation).
Runs in GitHub Actions (`.github/workflows/post-telegram.yml`, every 15 min) in the same repo as the Instagram poster, fully separate:
own workflow, own state file (`telegram/tg_state.json`), never edits `queue.csv` or `post_cloud.py`. A Telegram failure cannot block Instagram.

**Order and pace = Instagram's.** It follows `queue.csv`: a question goes to Telegram once its Instagram row is `posted`
(so the same question appears on both within ~15 min; 24/day, 06:00-24:00 IST, because Instagram sets the pace). Instagram paused -> Telegram pauses.
`SKIPPED`/`FAILED` Instagram rows are never sent. Rows with no entry in `questions.json` are ignored.

## Files
- `questions.json` - poll-ready text per queue path (`queue/VJ_Q01.mp4`): question (English + Hindi in brackets, exam name/year kept), options, correct index, explanation (<=200 chars, cut at a sentence end, nothing reworded). Limits: question 300, option 100, explanation 200.
- `build_questions.py <q_all.json> <PREFIX> --final-dir <FINAL>` - adds a topic (run once per new topic, then push `questions.json`). Only questions that have a finished reel are added. Q numbers are matched to reels by the number in the file name.
- `post_telegram.py` - `--dry` shows the next 3 posts exactly as they will appear; `--force` posts the next one now; `--queue F` reads another queue copy.
- `tg_state.json` - what was sent (message ids) / failed. To retry a failed one, delete its entry under `failed`.

## One-time setup (owner)
1. Telegram -> @BotFather -> /newbot -> copy the token.
2. Add the bot as **administrator** of the channel (permission: post messages).
3. GitHub repo mypersonalwork07/reel-poster -> Settings -> Secrets -> Actions: `TG_BOT_TOKEN` (the token) and `TG_CHAT_ID` (`@channelusername`, or the numeric id like -100123...).
Test: Actions -> post-telegram -> Run workflow -> tick "force" (posts one question).
Not in the channel? The workflow just logs "not set" and sends nothing.
