#!/usr/bin/env python3
"""Publish the next due reel from reels/queue.json (one per run), then commit + push the PUBLISHED marker.
A queue item is due when its slot_utc is at most 20 minutes away (the scheduled run fires a few minutes early).
Usage: ig_queue.py [--dry-run]   |   ig_queue.py --status"""
import datetime, json, os, subprocess, sys
REPO_DIR = os.environ.get("AMIN_MEDIA_DIR", "/home/user/amin-media")
q = json.load(open(os.path.join(REPO_DIR, "reels", "queue.json")))["queue"]
now = datetime.datetime.now(datetime.timezone.utc)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_recent = None
def on_instagram(n):
    """Safety net against double posts: is this reel's caption opening already among the latest posts?"""
    global _recent
    if _recent is None:
        from ig_publish import call, IG_USER
        _recent = [m.get("caption", "") for m in call(f"{IG_USER}/media", {"fields": "caption", "limit": "15"}).get("data", [])]
    head = open(os.path.join(REPO_DIR, "reels", n, "caption.txt"), encoding="utf-8").read().strip().split("\n")[0][:40]
    return any(c.strip().startswith(head) for c in _recent)
done = lambda n: os.path.exists(os.path.join(REPO_DIR, "reels", n, "PUBLISHED.txt"))
slot = lambda x: datetime.datetime.strptime(x["slot_utc"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
if "--status" in sys.argv:
    for x in q: print(x["baghdad"], "DONE " if done(x["name"]) else "     ", x["name"])
    sys.exit()
due = [x for x in q if not done(x["name"]) and slot(x) <= now + datetime.timedelta(minutes=20)]
if not due: print("nothing due", now.isoformat()); sys.exit()
item = min(due, key=slot)
if on_instagram(item["name"]):
    open(os.path.join(REPO_DIR, "reels", item["name"], "PUBLISHED.txt"), "w").write("already on Instagram (found by caption)\n")
    print("already on Instagram, marked:", item["name"])
    due = [x for x in due if x is not item]
    if not due: sys.exit()
    item = min(due, key=slot)
args = [sys.executable, os.path.join(REPO_DIR, "tools", "ig_reel.py"), item["name"]] + (["--dry-run"] if "--dry-run" in sys.argv else [])
subprocess.run(args, check=True)
if "--dry-run" in sys.argv: sys.exit()
g = lambda *a: subprocess.run(["git", "-C", REPO_DIR, *a], check=True)
g("add", "-A"); g("-c", "user.email=noreply@anthropic.com", "-c", "user.name=Claude", "commit", "-qm", f"Published {item['name']}")
for _ in range(4):
    if subprocess.run(["git", "-C", REPO_DIR, "-c", "push.negotiate=true", "push", "-q", "origin", "main"]).returncode == 0: break
    subprocess.run(["git", "-C", REPO_DIR, "pull", "-q", "--rebase", "origin", "main"])
late = [x["name"] for x in due if x is not item]
if late: print("still overdue (will go next run):", late)
