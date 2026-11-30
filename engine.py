"""Hiresume reel engine: JSON spec -> 1080x1920 animated MP4 with Kokoro voiceover + captions.
Usage: python3 engine.py spec.json out.mp4
"""
import json, sys, math, subprocess, os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import soundfile as sf
from kokoro_onnx import Kokoro

W, H, FPS = 1080, 1920, 30
TTS_DIR = os.path.expanduser("~/tts")
FD = "/usr/share/fonts/opentype/inter/"
def F(name, size): return ImageFont.truetype(FD + name, size)

BG1, BG2 = (9, 13, 30), (20, 26, 64)
WHITE = (255, 255, 255); MUTED = (160, 170, 200)
ACC = (124, 108, 255); GREEN = (0, 214, 160); RED = (255, 90, 95); YEL = (255, 200, 60)

def clamp(x, a=0, b=1): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eback(x):
    x = clamp(x); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def prog(t, s, d): return clamp((t - s) / d)

def wrap(text, font, maxw, d):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if d.textlength(test, font=font) <= maxw: cur = test
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def text_c(d, y, text, font, fill, alpha=255, x=None):
    tw = d.textlength(text, font=font)
    d.text(((W - tw) / 2 if x is None else x, y), text, font=font, fill=fill + (int(alpha),))

def rrect(d, box, r, fill=None, outline=None, width=0):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)

# ---------- background ----------
def make_blob(size, color):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((size * .2, size * .2, size * .8, size * .8), fill=color + (110,))
    return im.filter(ImageFilter.GaussianBlur(size // 7))
grad = np.zeros((H, W, 3), np.uint8)
for i in range(3): grad[:, :, i] = np.linspace(BG1[i], BG2[i], H)[:, None]
BASE = Image.fromarray(grad).convert("RGBA")
BLOB_A, BLOB_B = make_blob(900, ACC), make_blob(800, GREEN)

def background(T):
    im = BASE.copy()
    im.alpha_composite(BLOB_A, (int(-250 + 120 * math.sin(T * .35)), int(150 + 140 * math.cos(T * .27))))
    im.alpha_composite(BLOB_B, (int(500 + 110 * math.cos(T * .3)), int(1100 + 120 * math.sin(T * .22))))
    d = ImageDraw.Draw(im)
    # brand bar
    f = F("Inter-ExtraBold.otf", 40)
    rrect(d, (60, 110, 116, 166), 14, fill=ACC + (255,))
    d.text((74, 112), "H", font=f, fill=WHITE + (255,))
    d.text((132, 112), "hiresume", font=f, fill=WHITE + (255,))
    d.text((132 + d.textlength("hiresume", font=f), 112), ".in", font=f, fill=GREEN + (255,))
    return im

# ---------- visuals ----------
def v_hook(im, d, t, dur, p):
    y = p.get("y", 520)
    if p.get("kicker"):
        a = eo(prog(t, 0, .4))
        f = F("Inter-Bold.otf", 44)
        tw = d.textlength(p["kicker"].upper(), font=f)
        rrect(d, ((W - tw) / 2 - 30, y - 110, (W + tw) / 2 + 30, y - 40), 35, fill=ACC + (int(70 * a),), outline=ACC + (int(255 * a),), width=3)
        text_c(d, y - 103, p["kicker"].upper(), f, WHITE, 255 * a)
    big = F("InterDisplay-Black.otf", p.get("size", 128))
    for i, line in enumerate(p["lines"]):
        k = eback(prog(t, .15 + i * .22, .5)); a = eo(prog(t, .15 + i * .22, .35))
        col = tuple(p["colors"][i]) if p.get("colors") else WHITE
        text_c(d, y + i * (p.get("size", 128) * 1.1) + 60 * (1 - k), line, big, col, 255 * a)
    if p.get("sub"):
        a = eo(prog(t, .9, .5)); f = F("Inter-Medium.otf", 48)
        yy = y + len(p["lines"]) * p.get("size", 128) * 1.1 + 50
        for j, ln in enumerate(wrap(p["sub"], f, 880, d)):
            text_c(d, yy + j * 64, ln, f, MUTED, 255 * a)
    if p.get("timer"):
        n = p["timer"]; cx, cy, r = W / 2, y + 640, 150
        frac = clamp(t / max(dur, .1))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 40), width=18)
        d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * (1 - frac), fill=YEL + (255,), width=18)
        num = str(max(0, math.ceil(n * (1 - frac))))
        f = F("InterDisplay-Black.otf", 130); tw = d.textlength(num, font=f)
        d.text((cx - tw / 2, cy - 82), num, font=f, fill=WHITE + (255,))
        text_c(d, cy + r + 30, "SECONDS", F("Inter-Bold.otf", 40), MUTED)

def v_resume_scan(im, d, t, dur, p):
    a = eo(prog(t, 0, .5)); off = 80 * (1 - a)
    x0, y0, x1, y1 = 170, 330 + off, 910, 1260 + off
    rrect(d, (x0, y0, x1, y1), 28, fill=(250, 250, 255, int(255 * a)))
    g = (205, 210, 225, int(255 * a)); dk = (40, 45, 70, int(255 * a))
    rrect(d, (x0 + 60, y0 + 60, x0 + 420, y0 + 110), 10, fill=dk)
    rrect(d, (x0 + 60, y0 + 135, x0 + 340, y0 + 165), 8, fill=ACC + (int(255 * a),))
    rrect(d, (x0 + 60, y0 + 215, x0 + 520, y0 + 245), 8, fill=dk)
    for i in range(14):
        yy = y0 + 290 + i * 42
        if i in (5, 10): rrect(d, (x0 + 60, yy, x0 + 360, yy + 26), 8, fill=dk); continue
        rrect(d, (x0 + 60, yy, x1 - 60 - (i * 37 % 160), yy + 20), 8, fill=g)
    # scanning highlight on top third
    s = prog(t, .7, 1.2)
    if s > 0:
        hh = 300 * eo(s)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        rrect(od, (x0 + 25, y0 + 35, x1 - 25, y0 + 35 + hh), 20, fill=YEL + (70,), outline=YEL + (255,), width=6)
        im.alpha_composite(ov)
        # eye scan line sweeping
        sx = x0 + 60 + (x1 - x0 - 120) * (0.5 + 0.5 * math.sin(t * 5))
        d.ellipse((sx - 16, y0 + 70 + hh * .4 - 16, sx + 16, y0 + 70 + hh * .4 + 16), fill=YEL + (230,))
    if p.get("labels"):
        f = F("Inter-Bold.otf", 42)
        for i, lab in enumerate(p["labels"]):
            k = eback(prog(t, 1.6 + i * .35, .45))
            if k <= 0: continue
            tw = d.textlength(lab, font=f); cx = W / 2 + (i - (len(p["labels"]) - 1) / 2) * 300
            yy = y1 + 10 - 20 * k + 30
            rrect(d, (cx - tw / 2 - 26, yy, cx + tw / 2 + 26, yy + 70), 35, fill=(20, 26, 64, 235), outline=YEL + (255,), width=3)
            d.text((cx - tw / 2, yy + 10), lab, font=f, fill=WHITE + (255,))

def card_text(d, box, label, text, col, a, strike=0.0):
    x0, y0, x1, y1 = box
    rrect(d, box, 26, fill=(14, 18, 42, int(235 * a)), outline=col + (int(255 * a),), width=5)
    fl = F("Inter-ExtraBold.otf", 38)
    rrect(d, (x0 + 30, y0 - 32, x0 + 60 + d.textlength(label, font=fl), y0 + 30), 30, fill=col + (int(255 * a),))
    d.text((x0 + 45, y0 - 26), label, font=fl, fill=(10, 10, 20, int(255 * a)))
    f = F("Inter-SemiBold.otf", 54)
    lines = wrap(text, f, x1 - x0 - 90, d)
    ty = y0 + 70
    for ln in lines:
        d.text((x0 + 45, ty), ln, font=f, fill=WHITE + (int(255 * a),))
        if strike > 0:
            lw = d.textlength(ln, font=f) * strike
            d.line((x0 + 40, ty + 34, x0 + 45 + lw, ty + 34), fill=RED + (int(255 * a),), width=7)
        ty += 72

def v_bad_good(im, d, t, dur, p):
    if p.get("title"):
        a = eo(prog(t, 0, .4)); f = F("InterDisplay-Black.otf", 80)
        for j, ln in enumerate(wrap(p["title"], f, 940, d)):
            text_c(d, 330 + j * 92, ln, f, WHITE, 255 * a)
    a1 = eo(prog(t, .2, .45))
    card_text(d, (90, 620 + 40 * (1 - a1), 990, 900 + 40 * (1 - a1)), p.get("bad_label", "WEAK"), p["bad"], RED, a1,
              strike=eo(prog(t, p.get("strike_at", 1.4), .6)))
    ga = p.get("good_at", 2.0); a2 = eo(prog(t, ga, .5))
    if a2 > 0:
        card_text(d, (90, 990 + 60 * (1 - a2), 990, 1270 + 60 * (1 - a2)), p.get("good_label", "STRONG"), p["good"], GREEN, a2)

def v_chips(im, d, t, dur, p):
    a = eo(prog(t, 0, .4)); f = F("InterDisplay-Black.otf", 84)
    for j, ln in enumerate(wrap(p["title"], f, 940, d)):
        text_c(d, 360 + j * 96, ln, f, WHITE, 255 * a)
    fc = F("Inter-Bold.otf", 50)
    x, y, rows = 0, 0, [[]]
    for c in p["chips"]:
        w = d.textlength(c, font=fc) + 80
        if sum(r[1] + 24 for r in rows[-1]) + w > 940: rows.append([])
        rows[-1].append((c, w))
    yy = 640
    idx = 0
    for r in rows:
        tot = sum(w for _, w in r) + 24 * (len(r) - 1); xx = (W - tot) / 2
        for c, w in r:
            k = eback(prog(t, .5 + idx * .25, .4))
            if k > 0:
                matched = idx in p.get("match", [])
                col = GREEN if matched and t > .5 + idx * .25 + .6 else ACC
                cx, cy = xx + w / 2, yy + 45; hw, hh = w / 2 * k, 45 * k
                rrect(d, (cx - hw, cy - hh, cx + hw, cy + hh), int(45 * k) or 1, fill=col + (60,), outline=col + (255,), width=4)
                if k > .8: d.text((xx + 40, yy + 14), c, font=fc, fill=WHITE + (255,))
            xx += w + 24; idx += 1
        yy += 120
    if p.get("foot"):
        a = eo(prog(t, .5 + idx * .25 + .3, .5)); f2 = F("Inter-Medium.otf", 46)
        for j, ln in enumerate(wrap(p["foot"], f2, 880, d)):
            text_c(d, yy + 60 + j * 62, ln, f2, MUTED, 255 * a)

def v_list_item(im, d, t, dur, p):
    k = eback(prog(t, 0, .5)); a = eo(prog(t, 0, .35))
    f = F("InterDisplay-Black.otf", int(300 * max(k, .01)))
    text_c(d, 300 + 150 * (1 - k), str(p["n"]), f, ACC, 255 * a)
    a2 = eo(prog(t, .35, .45)); fh = F("InterDisplay-Black.otf", 88)
    yy = 680
    for j, ln in enumerate(wrap(p["head"], fh, 940, d)):
        text_c(d, yy + 30 * (1 - a2), ln, fh, tuple(p.get("head_color", WHITE)), 255 * a2); yy += 100
    if p.get("bad"):
        a3 = eo(prog(t, .8, .45))
        card_text(d, (90, yy + 70, 990, yy + 260), "INSTEAD", p["bad"], GREEN, a3)

def v_score_cta(im, d, t, dur, p):
    a = eo(prog(t, 0, .4)); f = F("InterDisplay-Black.otf", 80)
    for j, ln in enumerate(wrap(p["title"], f, 940, d)):
        text_c(d, 320 + j * 92, ln, f, WHITE, 255 * a)
    cx, cy, r = W / 2, 820, 220
    s = eo(prog(t, .4, 1.8)); v = p["from"] + (p["to"] - p["from"]) * s
    col = RED if v < 60 else (YEL if v < 75 else GREEN)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 35), width=30)
    d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 3.6 * v, fill=col + (255,), width=30)
    num = str(int(round(v))); fn = F("InterDisplay-Black.otf", 170); tw = d.textlength(num, font=fn)
    d.text((cx - tw / 2, cy - 115), num, font=fn, fill=WHITE + (255,))
    text_c(d, cy + 75, "ATS SCORE", F("Inter-Bold.otf", 40), MUTED)
    k = eback(prog(t, 1.8, .5))
    if k > 0:
        pulse = 1 + .03 * math.sin(t * 6)
        fu = F("InterDisplay-Black.otf", 72); u = p.get("url", "hiresume.in")
        tw = d.textlength(u, font=fu); bw, bh = (tw + 120) * k * pulse / 2, 70 * k * pulse
        by = 1160
        rrect(d, (cx - bw, by - bh, cx + bw, by + bh), int(bh), fill=GREEN + (255,))
        if k > .85: d.text((cx - tw / 2, by - 46), u, font=fu, fill=(8, 12, 28, 255))

VIS = dict(hook=v_hook, resume_scan=v_resume_scan, bad_good=v_bad_good, chips=v_chips,
           list_item=v_list_item, score_cta=v_score_cta)

# ---------- captions ----------
def draw_caption(d, words, idx):
    if idx < 0: return
    chunk_start = (idx // 3) * 3
    chunk = words[chunk_start:chunk_start + 3]
    f = F("InterDisplay-Black.otf", 74)
    sp = d.textlength(" ", font=f)
    widths = [d.textlength(w, font=f) for w in chunk]
    tot = sum(widths) + sp * (len(chunk) - 1)
    x = (W - tot) / 2; y = 1390
    rrect(d, (x - 34, y - 18, x + tot + 34, y + 104), 26, fill=(0, 0, 0, 150))
    for i, w in enumerate(chunk):
        cur = chunk_start + i == idx
        d.text((x, y), w, font=f, fill=(YEL if cur else WHITE) + (255,))
        x += widths[i] + sp

# ---------- main ----------
def main(spec_path, out):
    spec = json.load(open(spec_path))
    k = Kokoro(os.path.join(TTS_DIR, "kokoro.onnx"), os.path.join(TTS_DIR, "voices.bin"))
    voice, speed = spec.get("voice", "am_michael"), spec.get("speed", 1.05)
    audio, sr, scenes, T = [], 24000, [], 0.0
    for sc in spec["scenes"]:
        samples, sr = k.create(sc.get("tts", sc["vo"]), voice=voice, speed=speed, lang="en-us")
        lead, tail = 0.15, sc.get("pause", 0.35)
        seg = np.concatenate([np.zeros(int(lead * sr)), samples, np.zeros(int(tail * sr))])
        speech = len(samples) / sr
        words = sc["vo"].split()
        wts = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 2 for w in words])
        starts = [T + lead + speech * wts[i] / wts[-1] for i in range(len(words))]
        dur = len(seg) / sr
        scenes.append(dict(sc=sc, start=T, dur=dur, words=words, wstarts=starts))
        audio.append(seg); T += dur
    wav = out + ".wav"
    voice_track = np.concatenate(audio)
    if spec.get("music", True):
        from music import make_track, duck_mix
        mus = make_track(len(voice_track) / sr + 0.1, sr, bpm=spec.get("bpm", 96), seed=spec.get("music_seed", 0))
        voice_track = duck_mix(voice_track, mus, sr)
    sf.write(wav, voice_track.astype(np.float32), sr)
    nframes = int(T * FPS) + 1
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
                          stdin=subprocess.PIPE)
    for fi in range(nframes):
        tg = fi / FPS
        s = next((x for x in scenes if x["start"] <= tg < x["start"] + x["dur"]), scenes[-1])
        im = background(tg); d = ImageDraw.Draw(im)
        tl = tg - s["start"]
        # scene transition: fade-in first 0.2s
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        VIS[s["sc"]["visual"]](layer, ld, tl, s["dur"], s["sc"].get("p", {}))
        if tl < .2 and s is not scenes[0]:
            arr = np.array(layer); arr[..., 3] = (arr[..., 3] * (tl / .2)).astype(np.uint8); layer = Image.fromarray(arr)
        im.alpha_composite(layer)
        idx = -1
        for i, st in enumerate(s["wstarts"]):
            if tg >= st: idx = i
        draw_caption(ImageDraw.Draw(im), s["words"], idx)
        # progress bar
        ImageDraw.Draw(im).rectangle((0, H - 10, W * tg / T, H), fill=ACC + (255,))
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav)
    print(f"{out}: {T:.1f}s")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
