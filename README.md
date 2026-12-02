# hiresume-reels-2
Daily Instagram reels for @hiresume.ai (hiresume.in). Audience: GLOBAL job seekers (US/UK/EU/India/Gulf). English voiceover.

## Render
```
pip install --break-system-packages kokoro-onnx soundfile pillow numpy
mkdir -p ~/tts && cd ~/tts
curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx && mv kokoro-v1.0.onnx kokoro.onnx
curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin && mv voices-v1.0.bin voices.bin
python3 engine_noir.py specs/YYYY-MM-DD.json videos/YYYY-MM-DD-noir.mp4   # CURRENT style (engine.py = old style, do not use)
```
STYLE = noir (approved by Ranjith, modeled on a viral reference): dark bg, hot-pink accent, heavy tight type, fast one-idea beats,
phone mockups, cream STEP 0X/03 guide cards, small captions, procedural SFX + quiet music. Music is deliberately low — do not raise it.
Spec format: see specs/2026-11-30.json and specs/2026-12-01.json ("beats" list). Visual types in engine_noir.py:
big (hook lines/counter), slam (kicker + one huge word), phone_ats (score ring + keyword FOUND/MISSING rows), guide_list (3-item guide card),
step_title (JD title vs yours), step_keywords (their word vs synonym chips), step_rewrite (BEFORE struck / AFTER), step_format (columns vs single), cta.
Give step_rewrite beats "pad": 1.1 (and guide_list 0.5) so the AFTER line is on screen long enough. First beat is shown fully formed on frame 0 (hook_offset) — make it a strong scroll-stopper.
Set "header" on step cards to a short uppercase topic label. Pattern that works: hook -> 2-3 fast slams -> proof visual -> guide steps -> cta. 18-30s.
`vo` = on-screen caption text, `tts` = pronunciation override (say "hire resume dot in", "A.T.S.").

## CURRENT STYLE = PULSE (from 2026-12-05 on) — engine_pulse.py
Ranjith asked on 2026-12-02 for all next videos to follow a story-ad reference (hirin.ai style). `engine_noir.py` is now the previous style; keep it only for re-renders of old reels.
```
python3 engine_pulse.py specs/YYYY-MM-DD.json videos/YYYY-MM-DD-pulse.mp4
```
Reference spec: specs/sample-pulse.json (tailoring per job; sample only, never posted).
Look: every beat gets its own full-screen background (`"bg"`: dark / light / violet / pink) and colours alternate beat to beat; segmented story bar + hiresume.in wordmark + mono label on top;
centered type; violet→pink gradient accent; glitch-slice cut into every beat; no captions (the on-screen words carry it); VO stays on.
HOOK RULE (Ranjith, 2026-12-03: "hook must stop the scroll", the old counter hook was too slow): beat 1 is ALWAYS `"v": "inbox"` — rejection emails keep landing in an inbox with a ping each (~6 per second) and a climbing pink counter, impact hit on frame 0, fully formed on frame 0.
Use `"speed": 1.15`, `"hook_extra": 0.2`, `"sample": true`, VO max ~10 words / under 3 s (e.g. "Rejected again? It's not you. It's your resume."). Adapt `title` (≤ 10 chars: REJECTED. / GHOSTED. / NO REPLY.), `kicker`, `count_label` and optional `rows` ([[sender, subject ≤ 40 chars]], generic senders only, never real company names) to the topic.
Story arc that works: inbox hook → 3–4 one-word "VERB." beats with a timestamp `sub` (APPLIED. 9:02 AM …), `"min": 0.8` each →
product-UI proof card (rows/chat/shortlist, `"sample": true` puts a SAMPLE DATA tag on illustrative data) → light-bg reframe hook → violet/pink 3-step `rows` card ("01  …") → strike (old way → new way) →
stack (4 short lines alternating white/accent) → **fixnow** closing card (pink bg).
Visuals (params in engine_pulse.py docstrings): hook, word, counter, rows, chat, shortlist, strike, stack, end.
Text limits: word ≤ ~12 chars (auto-fits), row labels ≤ ~28 chars, stack lines ≤ ~16 chars, chat bubbles ≤ ~60 chars. 9–12 beats, 20–30 s.
CLOSING CARD (Ranjith, 2026-12-03): always end with `"v": "fixnow"`, `"bg": "pink"`, `"pad": 1.5`, `"speed": 1.15`, VO "Fix your resume now. No subscriptions, we hate them. Not even a sign-up required."
(tts "Fix your resume, now! No subscriptions. We hate them. Not even a sign-up required."), p: label "BEFORE YOUR NEXT APPLICATION", line_a "Fix your resume", line_b "now.",
checks [["No", "No subscriptions. We hate them."], ["Not", "Not even a sign-up required."]] (each pops in when the VO says its cue word), button "Fix my resume  →", wordmark "hiresume.in".
It carries the hurry-up feel: a clock that speeds up (starts softly on the beat before), heartbeat, impact on "now.", pops per check, riser + impact + ding on the pulsing button. Never say the fix is free.

## Rules
- Facts must be accurate; no invented stats. Product claims: ATS score is FREE; resume fix is PAID (never say fix is free).
- Global examples (no India-only references, no ₹, no "freshers"). ~25–35s, 5 scenes, last scene = score_cta.
- Public video URL for Metricool: https://raw.githubusercontent.com/Ranjit1835/hiresume-reels-2/main/videos/YYYY-MM-DD-noir.mp4

## Posting schedule (global audience)
- Main REEL: 00:35 IST on the target date (≈ US East 2 PM, UK 7 PM).
- SECOND REEL (normal REEL, NOT a trial reel — hiresume.ai is below Instagram's follower requirement for Trial Reels; Instagram rejected one on 2026-12-01), different topic: 18:30 IST same date (≈ US East 8 AM, UK 1 PM, Gulf 5 PM). Files: specs/DATE-trial.json, videos/DATE-trial.mp4; posted.md row with "(trial)".
- Never overwrite an mp4 Metricool already fetched; if re-rendering, use a new filename (e.g. -v2) because raw.githubusercontent caches.

## Hooks (both channels)
Write 5 candidate hooks for every video and score them: `python3 vendor/youtube-agent-skill/yt-script/hookscore.py --hook "..."` (formulas in vendor/youtube-agent-skill/yt-script/hooks.json). Use the top scorer as the first beat (it must still be true and fit the topic). For YouTube titles, check title + cover text as a pair with vendor/youtube-agent-skill/yt-package/title.py. Tools are MIT-licensed (see vendor/youtube-agent-skill/LICENSE).
