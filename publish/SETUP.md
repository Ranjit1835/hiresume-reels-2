# Free auto-posting setup (Instagram + YouTube) — do this once on a laptop

Total time: about 45–60 minutes. Cost: ₹0. When you finish, tell Claude "setup done" so it can queue a test post.

How it works: the daily Claude tasks render videos and add them to `publish/queue.json` in this repo.
A free GitHub Actions workflow (`.github/workflows/publish.yml`) wakes up every 15 minutes and posts anything that is due.

---

## Part 1 — Instagram (do it for BOTH accounts: hiresume.ai and the new SWE/AI channel)

**1. Make each account professional.** Instagram app → Settings → *Account type and tools* → *Switch to professional account* (Creator or Business). Skip if already done.

**2. Create a Meta app.**
- Go to https://developers.facebook.com → log in → *My Apps* → *Create App*.
- Use case: **"Manage messaging & content on Instagram"** (this is the *Instagram API with Instagram login*).
- Finish the wizard (app name e.g. `ranjith-autopost`).

**3. Add the publishing permission.** In the app dashboard → *Use cases* → the Instagram use case → *Customize* → make sure **instagram_business_basic** and **instagram_business_content_publish** are added.

**4. Add both Instagram accounts as testers.** App dashboard → *App roles* → *Roles* → *Add people* → *Instagram Tester* → enter `hiresume.ai`, then the channel username.
Then on each Instagram account (web: instagram.com → Settings → *Apps and websites* → *Tester invites*) → **Accept**.

**5. Generate a token per account.** App dashboard → Instagram use case → *API setup with Instagram login* → *Generate access tokens* → *Add account* → log in with the account → copy the token. Do it for both.

**6. Get each account's user ID.** In a terminal (or just paste the URL in a browser), with the token:
```
curl "https://graph.instagram.com/v23.0/me?fields=user_id,username&access_token=PASTE_TOKEN"
```
Copy the `user_id` number.

**7. Put them in GitHub.** https://github.com/Ranjit1835/hiresume-reels-2 → *Settings* → *Secrets and variables* → *Actions* → *New repository secret*:

| Secret name | Value |
|---|---|
| `IG_TOKEN_HIRESUME` | token for hiresume.ai |
| `IG_USER_HIRESUME` | user_id for hiresume.ai |
| `IG_TOKEN_CHANNEL` | token for the channel account |
| `IG_USER_CHANNEL` | user_id for the channel account |

**8. Auto-refresh (tokens last 60 days).** https://github.com/settings/personal-access-tokens → *Generate new token* (fine-grained) → Repository access: *Only select repositories* → `hiresume-reels-2` → Permissions → Repository → **Secrets: Read and write** → generate → add it as repo secret **`GH_PAT`**. The `refresh-instagram-tokens` workflow then renews the Instagram tokens every week by itself.

---

## Part 2 — YouTube (new channel)

> Important: until Google audits your API project, every video uploaded through the API is locked to **private**.
> The audit is free but can take a while. Until it is approved, YouTube uploads stay manual (Claude will give you the files).

**1. Google Cloud project.** https://console.cloud.google.com → new project `channel-uploader` → *APIs & Services* → *Library* → **YouTube Data API v3** → *Enable*.

**2. OAuth consent screen.** *Google Auth Platform* (or *OAuth consent screen*) → User type **External** → app name, your email → Scopes: add `.../auth/youtube.upload` → Audience/Test users: add your Gmail → then **Publish app** (status "In production"). If you leave it in *Testing*, the refresh token dies after 7 days.

**3. OAuth client.** *Credentials* → *Create credentials* → *OAuth client ID* → Application type **Desktop app** → *Download JSON*.

**4. Get the refresh token (on your laptop).**
```
pip install google-auth-oauthlib
python publish/get_youtube_token.py path/to/client_secret.json
```
A browser opens → choose the Google account / brand channel that owns the YouTube channel → allow (ignore the "unverified app" warning: it is your own app → *Advanced* → *Go to app*).
Copy the three printed values into GitHub secrets: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.

**5. Apply for the audit.** https://support.google.com/youtube/contact/yt_api_form — describe it honestly: "Uploads my own educational Shorts to my own channel from a private script; one user; ~2 uploads per day."

**6. After the audit is approved:** repo *Settings* → *Secrets and variables* → *Actions* → *Variables* → new variable **`YT_ENABLED`** = `1`. From then on YouTube is automatic too.

---

## Part 3 — Turn it on
- Repo → *Actions* tab → if asked, click **"I understand my workflows, go ahead and enable them"**.
- Tell Claude **"setup done"**. It will queue one test post, watch it go out, then switch the daily tasks from Metricool to this queue.
