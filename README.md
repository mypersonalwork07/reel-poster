# Reel poster (cloud)

Posts one reel + Story of the same video to Instagram whenever the pace allows (settings.json), run by GitHub Actions every 15 minutes.
Videos are pre-cropped 4:5 in Supabase Storage (queue/Qnn.mp4), deleted after posting. State = queue.csv (committed by the workflow).

Secrets (GitHub > Settings > Secrets and variables > Actions): `IG_TOKEN`, `SUPABASE_KEY`. Nothing secret is in this repo.

Manual test: Actions tab > post-reels > Run workflow > tick "force".
Retry a failed row: clear its status cell in queue.csv. Pause: disable the workflow in the Actions tab.
