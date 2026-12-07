#!/usr/bin/env python3
"""Keep the TikTok channel in Buffer topped up from reels/queue.json (same slots as Instagram).
Buffer's free plan holds at most 10 scheduled posts per channel, so each run schedules the next
upcoming reels until 10 are waiting. Idempotent: a reel whose TikTok caption is already in Buffer
(scheduled, sending or sent) is never added again. The API key is injected by the network proxy.
Usage: tt_buffer.py [--dry-run] [--status]"""
import datetime, json, os, sys, urllib.request
REPO_DIR = os.environ.get("AMIN_MEDIA_DIR", "/home/user/amin-media")
REPO = "cdhhdfxx/amin-media"
ORG, CHANNEL, LIMIT = "6b161a9f235a228300bfb02b", "6b161eab5ead0a865d3d5fbf", 10

def gql(query, variables=None):
    req = urllib.request.Request("https://api.buffer.com", data=json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 headers={"Authorization": "Bearer proxy-injected", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r: d = json.load(r)
    if d.get("errors"): sys.exit(f"Buffer API error: {d['errors']}")
    return d["data"]

def buffer_posts():
    out = []
    for status in ("scheduled", "sending", "sent", "needs_approval"):  # the API returns nothing when several statuses are combined
        after = None
        while True:
            d = gql("""query($input: PostsInput!, $after: String) { posts(input: $input, first: 50, after: $after) {
                         edges { node { id status dueAt text } } pageInfo { hasNextPage endCursor } } }""",
                    {"input": {"organizationId": ORG, "filter": {"channelIds": [CHANNEL], "status": [status]}}, "after": after})["posts"]
            out += [e["node"] for e in d["edges"]]
            if not d["pageInfo"]["hasNextPage"]: break
            after = d["pageInfo"]["endCursor"]
    return out

q = json.load(open(os.path.join(REPO_DIR, "reels", "queue.json")))["queue"]
now = datetime.datetime.now(datetime.timezone.utc)
slot = lambda x: datetime.datetime.strptime(x["slot_utc"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
cap = lambda n: open(os.path.join(REPO_DIR, "reels", n, "tiktok_caption.txt"), encoding="utf-8").read().strip()
head = lambda t: t.strip().split("\n")[0][:40]
posts = buffer_posts()
heads = {head(p["text"] or "") for p in posts}
waiting = [p for p in posts if p["status"] in ("scheduled", "needs_approval")]
if "--status" in sys.argv:
    for p in sorted(posts, key=lambda p: p["dueAt"] or ""): print(p["dueAt"], p["status"], head(p["text"] or ""))
    sys.exit()
room = LIMIT - len(waiting)
todo = [x for x in q if slot(x) > now + datetime.timedelta(minutes=15) and head(cap(x["name"])) not in heads]
print(f"{len(waiting)} waiting in Buffer, room for {max(room, 0)}, {len(todo)} reels not yet in Buffer")
for x in sorted(todo, key=slot)[:max(room, 0)]:
    url = f"https://raw.githubusercontent.com/{REPO}/main/reels/{x['name']}/reel.mp4"
    inp = {"channelId": CHANNEL, "text": cap(x["name"]), "assets": [{"video": {"url": url}}], "mode": "customScheduled",
           "dueAt": slot(x).strftime("%Y-%m-%dT%H:%M:%S.000Z"), "schedulingType": "automatic", "needsApproval": False,
           "metadata": {"tiktok": {"isAiGenerated": True}}}
    if "--dry-run" in sys.argv: print("DRY", x["baghdad"], x["name"]); continue
    r = gql("""mutation($input: CreatePostInput!) { createPost(input: $input) { __typename
               ... on PostActionSuccess { post { id dueAt status } } ... on InvalidInputError { message } ... on LimitReachedError { message }
               ... on UnexpectedError { message } ... on UnauthorizedError { message } ... on NotFoundError { message } ... on RestProxyError { message } } }""",
            {"input": inp})["createPost"]
    if r["__typename"] != "PostActionSuccess":
        print("STOP", x["name"], r); break
    print("SCHEDULED", x["baghdad"], x["name"], r["post"]["id"])
