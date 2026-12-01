# SWE + AI Engineer channel — daily automation

Two shorts a day (Instagram Reels + YouTube Shorts), English, af_heart voice, global audience.
BOTH series use ONE approved style: the dark "canvas of cards" engine `cards/engine_cards.py` (Ranjith approved this look for all videos).
- Morning 08:35 IST: Software Engineer Day N — reference spec `cards/specs/2026-12-02-swe.py` (DNS). Header tag "SOFTWARE ENGINEER".
- Evening 19:35 IST: AI Engineer Day N — reference spec `cards/specs/2026-12-02-ai.py` (Tokens). Header tag "AI ENGINEER".
Card types: hero, list, hops (moving dot through a chain of systems; keyframes via "seq"), tokens, stat, cost, window, compare, term, question, cta.
Beat-relative timing inside a card: any param "<x>_beat": n  -> becomes "<x>_at" = start of the n-th beat on that card. Beats with "first": False continue the same card.
The isometric engine in iso/ is NOT used for the daily shorts.
Topics: `channel/calendar.md`. Log: `channel/posted.md`. Videos: `channel/videos/DATE-swe.mp4`, `channel/videos/DATE-ai.mp4`.

## Setup in a fresh session
```
pip install --break-system-packages kokoro-onnx soundfile pillow numpy tiktoken
mkdir -p ~/tts && cd ~/tts
curl -sSL -o kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -sSL -o voices.bin  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
mkdir -p ~/fonts && curl -sSL -o ~/fonts/NotoSansTelugu.ttf "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanstelugu/NotoSansTelugu%5Bwdth%2Cwght%5D.ttf"
# real GPT-4 tokenizer for AI demos (openaipublic host is blocked; GitHub LFS mirror, verified by tiktoken's expected hash)
mkdir -p /tmp/tkcache && curl -sSL -o /tmp/tkcache/9b5ad71b2ce5302211f9c61530b329a4922fc6a4 \
  https://media.githubusercontent.com/media/anelson/aiknife/master/instoken/tokens/cl100k_base/cl100k_base.tiktoken
sha256sum /tmp/tkcache/9b5ad71b2ce5302211f9c61530b329a4922fc6a4   # must be 223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7
export TIKTOKEN_CACHE_DIR=/tmp/tkcache
cd cards && python3 engine_cards.py specs/DATE-swe.py ../channel/videos/DATE-swe.mp4
cd cards && python3 engine_cards.py specs/DATE-ai.py ../channel/videos/DATE-ai.mp4
```

## Rules
- Accuracy first. Any number, command output or tool behaviour shown must be true; run commands/code locally when possible and show real output. If unsure, leave it out.
- Shorts 45–65 s. Hook on frame 0. One practical demo. One interview question. End with "Next: Day N+1 · <topic>".
- Keep chip text short (< 28 chars), terminal lines < 46 chars; hero lines <= 12 chars at size 104; list values < 30 chars.
- Check a contact sheet (ffmpeg fps=1 tile) before scheduling: no overflow, no overlap, nothing hidden behind header or captions.
- Never overwrite an mp4 already given to Metricool — use a new filename (raw.githubusercontent caches ~5 min).

## Hooks (both channels)
Write 5 candidate hooks for every video and score them: `python3 vendor/youtube-agent-skill/yt-script/hookscore.py --hook "..."` (formulas in vendor/youtube-agent-skill/yt-script/hooks.json). Use the top scorer as the first beat (it must still be true and fit the topic). For YouTube titles, check title + cover text as a pair with vendor/youtube-agent-skill/yt-package/title.py. Tools are MIT-licensed (see vendor/youtube-agent-skill/LICENSE).
