# hiresume-reels-2
Daily Instagram reels for @hiresume.ai (hiresume.in). Audience: GLOBAL job seekers (US/UK/EU/India/Gulf). English voiceover.

## Render
```
pip install --break-system-packages kokoro-onnx soundfile pillow numpy
mkdir -p ~/tts && cd ~/tts
curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx && mv kokoro-v1.0.onnx kokoro.onnx
curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin && mv voices-v1.0.bin voices.bin
python3 engine.py specs/YYYY-MM-DD.json videos/YYYY-MM-DD.mp4
```
Spec format: see specs/*.json. Visual types: hook, resume_scan, bad_good, chips, list_item, score_cta.
`vo` = on-screen caption text, `tts` = pronunciation override (say "hire resume dot in", "A.T.S.").

## Rules
- Facts must be accurate; no invented stats. Product claims: ATS score is FREE; resume fix is PAID (never say fix is free).
- Global examples (no India-only references, no ₹, no "freshers"). ~25–35s, 5 scenes, last scene = score_cta.
- Public video URL for Metricool: https://raw.githubusercontent.com/Ranjit1835/hiresume-reels-2/main/videos/YYYY-MM-DD.mp4
