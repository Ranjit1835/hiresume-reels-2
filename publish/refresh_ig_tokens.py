"""Refresh long-lived Instagram tokens (valid 60 days) and write them back to GitHub Actions secrets.
Needs secret GH_PAT: a fine-grained token for this repo with "Secrets: Read and write" permission."""
import os, base64, requests
from nacl import encoding, public

REPO = os.environ["GITHUB_REPOSITORY"]; PAT = os.environ["GH_PAT"]
H = {"Authorization": f"Bearer {PAT}", "Accept": "application/vnd.github+json"}

def put_secret(name, value):
    k = requests.get(f"https://api.github.com/repos/{REPO}/actions/secrets/public-key", headers=H, timeout=30).json()
    box = public.SealedBox(public.PublicKey(k["key"].encode(), encoding.Base64Encoder()))
    enc = base64.b64encode(box.encrypt(value.encode())).decode()
    r = requests.put(f"https://api.github.com/repos/{REPO}/actions/secrets/{name}", headers=H,
                     json={"encrypted_value": enc, "key_id": k["key_id"]}, timeout=30)
    r.raise_for_status()

for acc in [a.strip().upper() for a in os.environ.get("IG_ACCOUNTS", "HIRESUME,CHANNEL").split(",") if a.strip()]:
    tok = os.environ.get(f"IG_TOKEN_{acc}")
    if not tok: print("skip", acc, "(no token)"); continue
    r = requests.get("https://graph.instagram.com/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": tok}, timeout=30).json()
    if "access_token" not in r: print("refresh failed", acc, r); continue
    put_secret(f"IG_TOKEN_{acc}", r["access_token"]); print("refreshed", acc, "expires_in", r.get("expires_in"))
