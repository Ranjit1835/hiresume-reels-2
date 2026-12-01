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
