#!/usr/bin/env python3
"""Publish a reel to Instagram (@amin_trad_edu): reels/<name>/reel.mp4 + caption.txt in this repo.
The mp4 must already be pushed to main (Instagram fetches it from raw.githubusercontent.com).
Usage: ig_reel.py <name> [--dry-run]"""
import os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ig_publish import call, IG_USER, REPO
REPO_DIR = os.environ.get("AMIN_MEDIA_DIR", "/home/user/amin-media")
name = sys.argv[1]; dry = "--dry-run" in sys.argv
d = os.path.join(REPO_DIR, "reels", name)
done = os.path.join(d, "PUBLISHED.txt")
if os.path.exists(done): sys.exit(f"already published: {open(done).read()}")
caption = open(os.path.join(d, "caption.txt"), encoding="utf-8").read().strip()
url = f"https://raw.githubusercontent.com/{REPO}/main/reels/{name}/reel.mp4"
for _ in range(30):  # wait until the pushed file is publicly reachable
    try:
        urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=15); break
    except Exception: time.sleep(4)
cid = call(f"{IG_USER}/media", {"media_type": "REELS", "video_url": url, "caption": caption, "share_to_feed": "true"}, "POST")["id"]
for _ in range(60):  # video processing takes longer than images
    st = call(cid, {"fields": "status_code,status"})
    if st.get("status_code") == "FINISHED": break
    if st.get("status_code") == "ERROR": sys.exit(f"container {cid} failed: {st}")
    time.sleep(5)
else:
    sys.exit("timed out waiting for video processing")
if dry: print("DRY RUN OK", name, cid); sys.exit()
mid = call(f"{IG_USER}/media_publish", {"creation_id": cid}, "POST")["id"]
link = call(mid, {"fields": "permalink"}).get("permalink")
open(done, "w").write(link + "\n")
print("PUBLISHED:", name, link)
