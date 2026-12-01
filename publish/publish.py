"""Free auto-publisher (runs in GitHub Actions). Posts due items from publish/queue.json to Instagram (Reels / Trial Reels)
via the Instagram API with Instagram Login, and to YouTube (Shorts) via the YouTube Data API.

queue.json item:
{ "id": "2026-12-03-swe", "due": "2026-12-03T08:35:00+05:30", "status": "pending",
  "video": "channel/videos/2026-12-03-swe.mp4",            # path in this repo (public raw URL is built from it)
  "cover": "channel/videos/2026-12-03-swe.jpg",            # optional
  "instagram": {"account": "CHANNEL", "caption": "...", "trial": false},   # account -> secrets IG_TOKEN_<ACCOUNT>, IG_USER_<ACCOUNT>
  "youtube":   {"title": "...", "description": "...", "tags": ["..."]}       # optional; needs YT_* secrets and YT_ENABLED=1
}
"""
import json, os, sys, time, datetime as dt
import requests

REPO = os.environ.get("GITHUB_REPOSITORY", "Ranjit1835/hiresume-reels-2")
BRANCH = os.environ.get("MEDIA_BRANCH", "main")
IG_VER = os.environ.get("IG_API_VERSION", "v23.0")
QUEUE = os.path.join(os.path.dirname(__file__), "queue.json")
MAX_ATTEMPTS = 3

def raw_url(path): return f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{path}"
def log(*a): print(*a, flush=True)

# ---------------- Instagram ----------------
def ig_publish(item):
    ig = item["instagram"]; acc = ig["account"].upper()
    token, uid = os.environ.get(f"IG_TOKEN_{acc}"), os.environ.get(f"IG_USER_{acc}")
    if not token or not uid: raise RuntimeError(f"missing secrets IG_TOKEN_{acc} / IG_USER_{acc}")
    base = f"https://graph.instagram.com/{IG_VER}"
    data = {"media_type": "REELS", "video_url": raw_url(item["video"]), "caption": ig.get("caption", ""),
            "share_to_feed": "true", "access_token": token}
    if item.get("cover"): data["cover_url"] = raw_url(item["cover"])
    if ig.get("trial"): data["trial_params"] = json.dumps({"graduation_strategy": ig.get("graduation", "MANUAL")})
    r = requests.post(f"{base}/{uid}/media", data=data, timeout=60); j = r.json()
    if "id" not in j: raise RuntimeError(f"create container failed: {j}")
    cid = j["id"]; log("IG container", cid)
    for _ in range(60):  # up to ~15 min
        s = requests.get(f"{base}/{cid}", params={"fields": "status_code,status", "access_token": token}, timeout=30).json()
        code = s.get("status_code")
        if code == "FINISHED": break
        if code in ("ERROR", "EXPIRED"): raise RuntimeError(f"container {code}: {s}")
        time.sleep(15)
    else: raise RuntimeError("container not ready after 15 min")
    p = requests.post(f"{base}/{uid}/media_publish", data={"creation_id": cid, "access_token": token}, timeout=60).json()
    if "id" not in p: raise RuntimeError(f"publish failed: {p}")
    link = requests.get(f"{base}/{p['id']}", params={"fields": "permalink", "access_token": token}, timeout=30).json().get("permalink")
    return {"media_id": p["id"], "permalink": link}

# ---------------- YouTube ----------------
def yt_access_token():
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=30).json()
    if "access_token" not in r: raise RuntimeError(f"YouTube token refresh failed: {r}")
    return r["access_token"]

def yt_publish(item):
    y = item["youtube"]; at = yt_access_token()
    meta = {"snippet": {"title": y["title"][:100], "description": y.get("description", ""), "tags": y.get("tags", []), "categoryId": "27"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    init = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                         headers={"Authorization": f"Bearer {at}", "Content-Type": "application/json; charset=UTF-8",
                                  "X-Upload-Content-Type": "video/mp4"}, data=json.dumps(meta), timeout=60)
    if init.status_code != 200 or "Location" not in init.headers: raise RuntimeError(f"YouTube init failed: {init.status_code} {init.text[:300]}")
    with open(item["video"], "rb") as f: body = f.read()
    up = requests.put(init.headers["Location"], headers={"Authorization": f"Bearer {at}", "Content-Type": "video/mp4"}, data=body, timeout=600)
    if up.status_code not in (200, 201): raise RuntimeError(f"YouTube upload failed: {up.status_code} {up.text[:300]}")
    vid = up.json()["id"]; return {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": up.json().get("status", {}).get("privacyStatus")}

# ---------------- main ----------------
def main():
    q = json.load(open(QUEUE)); now = dt.datetime.now(dt.timezone.utc); changed = False
    for item in q:
        if item.get("status") not in ("pending", "partial"): continue
        if dt.datetime.fromisoformat(item["due"]) > now: continue
        res = item.setdefault("result", {}); item["attempts"] = item.get("attempts", 0) + 1; changed = True
        targets = []
        if item.get("instagram") and "instagram" not in res: targets.append(("instagram", ig_publish))
        if item.get("youtube") and "youtube" not in res and os.environ.get("YT_ENABLED") == "1": targets.append(("youtube", yt_publish))
        for name, fn in targets:
            try:
                res[name] = fn(item); log("OK", item["id"], name, res[name])
            except Exception as e:
                item.setdefault("errors", []).append(f"{now.isoformat()} {name}: {e}"); log("FAIL", item["id"], name, e)
        want = [n for n in ("instagram", "youtube") if item.get(n) and (n != "youtube" or os.environ.get("YT_ENABLED") == "1")]
        if all(n in res for n in want): item["status"] = "done"
        elif item["attempts"] >= MAX_ATTEMPTS: item["status"] = "failed"
        else: item["status"] = "partial" if res else "pending"
    if changed:
        json.dump(q, open(QUEUE, "w"), indent=1, ensure_ascii=False); log("queue updated")

if __name__ == "__main__":
    main()
