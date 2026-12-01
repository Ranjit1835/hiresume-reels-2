# SWE + AI Engineer channel — daily automation

Two shorts a day (Instagram Reels + YouTube Shorts), English, af_heart voice, global audience.
- Morning 08:35 IST: Software Engineer Day N — `iso/engine_iso2.py` (portrait spec like `iso/specs/short-swe-day01-dns.py`, world like `iso/specs/dns_world.py`).
- Evening 19:35 IST: AI Engineer Day N — `cards/engine_cards.py` (spec like `cards/specs/ai-day01-tokens.py`).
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
cd iso && python3 engine_iso2.py specs/<spec>.py ../channel/videos/DATE-swe.mp4
cd cards && python3 engine_cards.py specs/<spec>.py ../channel/videos/DATE-ai.mp4
```

## Rules
- Accuracy first. Any number, command output or tool behaviour shown must be true; run commands/code locally when possible and show real output. If unsure, leave it out.
- Shorts 45–65 s. Hook on frame 0. One practical demo. One interview question. End with "Next: Day N+1 · <topic>".
- Keep chip text short (< 28 chars), terminal lines < 46 chars (cards) / < 40 chars (iso portrait).
- Check a contact sheet (ffmpeg fps=1 tile) before scheduling: no overflow, no overlap, nothing hidden behind header or captions.
- Never overwrite an mp4 already given to Metricool — use a new filename (raw.githubusercontent caches ~5 min).
