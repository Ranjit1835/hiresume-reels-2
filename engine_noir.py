"""Hiresume 'noir' reel engine: dark + hot-pink, fast beat cuts, phone & guide-card mockups.
Usage: python3 engine_noir.py spec.json out.mp4
Spec: {"handle": "@hiresume.ai", "voice": "am_michael", "speed": 1.08, "music_seed": 3,
       "beats": [{"vo": "...", "tts": "...(optional)", "v": "<visual>", "p": {...}, "pad": 0.12}, ...]}
Visuals: big, slam, phone_ats, guide_list, step_title, step_keywords, step_format, cta
"""
import json, sys, math, subprocess, os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import soundfile as sf
from kokoro_onnx import Kokoro

W, H, FPS = 1080, 1920, 30
TTS_DIR = os.path.expanduser("~/tts")
ID = "/usr/share/fonts/opentype/inter/"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
_fc = {}
def F(name, size):
    k = (name, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(MONO if name == "mono" else ID + name, size)
    return _fc[k]

BG = (14, 11, 13); PINK = (255, 61, 139); WHITE = (245, 242, 240); GREY = (120, 112, 118)
CREAM = (239, 235, 227); INK = (22, 20, 22); OK = (40, 200, 140)

def clamp(x, a=0, b=1): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 4
def eback(x):
    x = clamp(x); c1 = 1.4; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def esm(x): x = clamp(x); return x ** 3 * (x * (6 * x - 15) + 10)
def prog(t, s, d): return clamp((t - s) / d)

def tracked_len(d, text, font, tr):
    return sum(d.textlength(c, font=font) for c in text) + tr * max(0, len(text) - 1)

def tracked(d, xy, text, font, fill, tr=-4):
    x, y = xy
    for c in text:
        d.text((x, y), c, font=font, fill=fill)
        x += d.textlength(c, font=font) + tr
    return x

def mono(d, xy, text, size=26, fill=PINK, a=255, tr=4):
    tracked(d, xy, text.upper(), F("mono", size), fill + (int(a),), tr)

def wrap(text, font, maxw, d, tr=0):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if tracked_len(d, t, font, tr) <= maxw: cur = t
        else: out.append(cur); cur = w
    if cur: out.append(cur)
    return out

# ---------- background ----------
yy, xx = np.mgrid[0:H, 0:W]
r = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * .45) / H) ** 2)
vig = np.clip(1 - r * 1.25, 0, 1)
base = np.zeros((H, W, 3), np.float32)
for i in range(3): base[..., i] = BG[i] * (0.55 + 0.6 * vig)
glow = np.exp(-(((xx - W * .7) / (W * .5)) ** 2 + ((yy - H * .25) / (H * .25)) ** 2))
for i, c in enumerate(PINK): base[..., i] += glow * c * 0.07
BASE = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
rng = np.random.default_rng(1)
GRAIN = [Image.fromarray(np.dstack([np.full((H // 2, W // 2), 255, np.uint8)] * 3 +
         [rng.integers(0, 14, (H // 2, W // 2), dtype=np.uint8)])).resize((W, H)) for _ in range(4)]

def background(T, handle):
    im = BASE.copy(); im.alpha_composite(GRAIN[int(T * 12) % 4])
    d = ImageDraw.Draw(im)
    d.ellipse((60, 86, 76, 102), fill=PINK + (255,))
    mono(d, (90, 80), handle, 24, GREY, tr=3)
    return im

# ---------- building blocks ----------
def big_lines(d, lines, colors, y, size, t, start=0, stagger=.12, x=70):
    f = F("InterDisplay-Black.otf", size)
    for i, ln in enumerate(lines):
        k = eo(prog(t, start + i * stagger, .35))
        if k <= 0: continue
        col = tuple(colors[i]) if colors else WHITE
        tracked(d, (x, y + i * size * .98 + 40 * (1 - k)), ln, f, col + (int(255 * k),), tr=-size * .045)

def phone(layer_size=(560, 1100)):
    pw, ph = layer_size
    im = Image.new("RGBA", (pw + 40, ph + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, pw + 20, ph + 20), 70, fill=(28, 26, 30, 255), outline=(70, 66, 72, 255), width=4)
    d.rounded_rectangle((34, 34, pw + 6, ph + 6), 58, fill=(12, 12, 14, 255))
    d.rounded_rectangle((pw / 2 - 60, 48, pw / 2 + 100, 82), 17, fill=(0, 0, 0, 255))
    f = F("Inter-SemiBold.otf", 24); d.text((70, 50), "9:41", font=f, fill=WHITE + (255,))
    return im, d

def place_phone(im, ph, t, cx=540, cy=1080, tilt=-5, scale=1.0):
    k = eo(prog(t, 0, .45))
    rot = ph.rotate(tilt * (1 - .3 * k), resample=Image.BICUBIC, expand=True)
    sc = (.9 + .1 * k) * scale
    rot = rot.resize((int(rot.width * sc), int(rot.height * sc)), Image.BICUBIC)
    if k < 1:
        a = np.array(rot); a[..., 3] = (a[..., 3] * k).astype(np.uint8); rot = Image.fromarray(a)
    shadow = Image.new("RGBA", rot.size, (0, 0, 0, 0))
    im.alpha_composite(rot, (int(cx - rot.width / 2), int(cy - rot.height / 2 + 80 * (1 - k))))

def paper(d, t, box=(90, 470, 990, 1330), header=("THE GUIDE", "HOW TO PASS THE ATS"), step=None):
    x0, y0, x1, y1 = box
    d.rounded_rectangle((x0 + 8, y0 + 14, x1 + 8, y1 + 14), 26, fill=(0, 0, 0, 120))
    d.rounded_rectangle(box, 26, fill=CREAM + (255,))
    mono(d, (x0 + 40, y0 + 36), header[0], 20, GREY, tr=3)
    hw = tracked_len(d, header[1].upper(), F("mono", 20), 3)
    mono(d, (x1 - 40 - hw, y0 + 36), header[1], 20, GREY, tr=3)
    if step:
        n, tot, frac = step
        segw = (x1 - x0 - 80 - 20 * (tot - 1)) / tot
        for i in range(tot):
            sx = x0 + 40 + i * (segw + 20)
            d.rounded_rectangle((sx, y1 - 50, sx + segw, y1 - 42), 4, fill=(215, 208, 200, 255))
            fill = 1 if i < n - 1 else (frac if i == n - 1 else 0)
            if fill > 0: d.rounded_rectangle((sx, y1 - 50, sx + segw * fill, y1 - 42), 4, fill=PINK + (255,))

def two_tone(d, xy, a, b, size, t, start=.05, maxw=820):
    f = F("InterDisplay-Black.otf", size); tr = -size * .04
    k = eo(prog(t, start, .4)); x, y = xy
    lines_a = wrap(a, f, maxw, d, tr); lines_b = wrap(b, f, maxw, d, tr) if b else []
    for i, ln in enumerate(lines_a):
        tracked(d, (x, y + i * size), ln, f, INK + (int(255 * k),), tr)
    for j, ln in enumerate(lines_b):
        k2 = eo(prog(t, start + .2, .4))
        tracked(d, (x, y + (len(lines_a) + j) * size), ln, f, PINK + (int(255 * k2),), tr)
    return y + (len(lines_a) + len(lines_b)) * size

# ---------- visuals ----------
def v_big(im, d, t, dur, p):
    if p.get("kicker"): mono(d, (70, 330), p["kicker"], 30, PINK, 255 * eo(prog(t, 0, .2)))
    big_lines(d, p["lines"], p.get("colors"), p.get("y", 380), p.get("size", 150), t)
    if p.get("counter"):
        c = p["counter"]; s = eo(prog(t, .1, min(dur * .8, 1.2)))
        v = c["from"] + (c["to"] - c["from"]) * s
        txt = (f"{int(round(v)):,}" + c.get("suffix", ""))
        tracked(d, (70, p.get("cy", 380)), txt, F("InterDisplay-Black.otf", 170), WHITE + (255,), tr=-7)
        mono(d, (76, p.get("cy", 380) + 190), c["label"], 26, PINK)

def v_slam(im, d, t, dur, p):
    mono(d, (70, 330), p.get("kicker", "NOT"), 30, PINK)
    k = eback(prog(t, 0, .25)); f = F("InterDisplay-Black.otf", int(p.get("size", 190) * (.85 + .15 * k)))
    tracked(d, (70, 380), p["word"], f, (tuple(p.get("color", WHITE))) + (int(255 * clamp(k)),), tr=-8)

def v_phone_ats(im, d, t, dur, p):
    if p.get("lines"): big_lines(d, p["lines"], p.get("colors"), 330, p.get("size", 120), t)
    ph, pd = phone()
    pd.text((70, 120), "ATS SCAN", font=F("mono", 26), fill=GREY + (255,))
    s = eo(prog(t, .2, 1.0)); v = int(p.get("from", 0) + (p["score"] - p.get("from", 0)) * s)
    col = PINK if v < 60 else OK
    cx, cy, rr = 300, 330, 150
    pd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(50, 46, 52, 255), width=22)
    pd.arc((cx - rr, cy - rr, cx + rr, cy + rr), -90, -90 + 3.6 * v, fill=col + (255,), width=22)
    fn = F("InterDisplay-Black.otf", 120); tw = pd.textlength(str(v), font=fn)
    pd.text((cx - tw / 2, cy - 78), str(v), font=fn, fill=WHITE + (255,))
    pd.text((cx - 62, cy + 52), "/ 100", font=F("mono", 26), fill=GREY + (255,))
    y = 530
    for i, (kw, hit) in enumerate(p["keywords"]):
        a = eo(prog(t, .5 + i * .12, .3))
        if a <= 0: continue
        pd.rounded_rectangle((60, y, 540, y + 78), 18, fill=(26, 24, 28, int(255 * a)))
        pd.text((90, y + 22), kw, font=F("Inter-SemiBold.otf", 30), fill=WHITE + (int(255 * a),))
        lab, c = ("FOUND", OK) if hit else ("MISSING", PINK)
        lw = pd.textlength(lab, font=F("mono", 22))
        pd.text((510 - lw, y + 27), lab, font=F("mono", 22), fill=c + (int(255 * a),))
        y += 92
    place_phone(im, ph, t, cy=p.get("cy", 1120))

def v_guide_list(im, d, t, dur, p):
    mono(d, (70, 330), "THE GUIDE · STEP BY STEP", 24, PINK)
    paper(d, t, header=("THE GUIDE", p.get("header", "HOW TO PASS THE ATS")))
    y = two_tone(d, (130, 560), p["title_a"], p["title_b"], 92, t)
    for i, item in enumerate(p["items"]):
        a = eo(prog(t, .5 + i * .3, .35)); yy = y + 70 + i * 120
        if a <= 0: continue
        d.text((130, yy + 18), f"0{i+1}", font=F("mono", 24), fill=PINK + (int(255 * a),))
        tracked(d, (200 + 30 * (1 - a), yy), item, F("InterDisplay-Bold.otf", 60), INK + (int(255 * a),), -2)
        d.line((130, yy + 92, 950, yy + 92), fill=(205, 198, 190, int(255 * a)), width=2)

def step_frame(d, t, dur, p):
    mono(d, (70, 330), "THE GUIDE · STEP BY STEP", 24, PINK)
    paper(d, t, header=(f"STEP 0{p['n']} / 0{p['of']}", p.get("header", "HOW TO PASS THE ATS")), step=(p["n"], p["of"], eo(t / dur)))
    return two_tone(d, (130, 560), p["title_a"], p.get("title_b", ""), 92, t)

def v_step_title(im, d, t, dur, p):
    y = step_frame(d, t, dur, p) + 60
    rows = [("JOB POST", p["jd"], INK, False), ("YOUR RESUME", p["bad"], GREY, True)]
    for i, (lab, txt, col, strike) in enumerate(rows):
        a = eo(prog(t, .4 + i * .3, .3)); yy = y + i * 150
        if a <= 0: continue
        d.text((130, yy), lab, font=F("mono", 22), fill=GREY + (int(255 * a),))
        f = F("InterDisplay-Bold.otf", 66)
        tracked(d, (130, yy + 36), txt, f, col + (int(255 * a),), -2)
        if strike:
            s = eo(prog(t, 1.1, .4)); w = tracked_len(d, txt, f, -2)
            d.line((126, yy + 76, 126 + w * s, yy + 76), fill=PINK + (255,), width=7)
            k = eback(prog(t, 1.5, .4))
            if k > 0: tracked(d, (150 + w, yy + 36), "→ " + p["jd"], f, PINK + (int(255 * clamp(k)),), -2)

def v_step_keywords(im, d, t, dur, p):
    y = step_frame(d, t, dur, p) + 70
    for i, (kw, good) in enumerate(p["pairs"]):
        a = eback(prog(t, .4 + i * .25, .35)); yy = y + i * 115
        if a <= 0: continue
        f = F("Inter-Bold.otf", 46); w = d.textlength(kw, font=f)
        fill = (OK if good else PINK)
        tint = tuple(int(c * .18 + cr * .82) for c, cr in zip(fill, CREAM))
        d.rounded_rectangle((130, yy, 130 + (w + 120) * clamp(a), yy + 88), 44, fill=tint + (255,), outline=fill + (255,), width=3)
        if a > .9:
            d.text((160, yy + 18), kw, font=f, fill=INK + (255,))
            mono(d, (130 + w + 140, yy + 30), "THEIR WORD" if good else "SYNONYM", 22, fill)

def v_step_rewrite(im, d, t, dur, p):
    y = step_frame(d, t, dur, p) + 50
    f = F("InterDisplay-Bold.otf", 54)
    a = eo(prog(t, .3, .3))
    if a > 0:
        d.text((130, y), p.get("label_a", "BEFORE"), font=F("mono", 22), fill=GREY + (int(255 * a),))
        ly = y + 36
        for ln in wrap(p["before"], f, 760, d, -2):
            tracked(d, (130, ly), ln, f, GREY + (int(255 * a),), -2)
            s = eo(prog(t, .8, .4)); w = tracked_len(d, ln, f, -2)
            if s > 0: d.line((126, ly + 34, 126 + w * s, ly + 34), fill=PINK + (255,), width=6)
            ly += 62
        y = ly + 40
    k = eo(prog(t, 1.3, .4))
    if k > 0:
        d.text((130, y), p.get("label_b", "AFTER"), font=F("mono", 22), fill=PINK + (int(255 * k),))
        ly = y + 36 + 20 * (1 - k)
        for ln in wrap(p["after"], f, 760, d, -2):
            tracked(d, (130, ly), ln, f, INK + (int(255 * k),), -2); ly += 62

def v_step_format(im, d, t, dur, p):
    y = step_frame(d, t, dur, p) + 60
    for i, cols in enumerate((2, 1)):
        a = eo(prog(t, .4 + i * .35, .35)); x0 = 130 + i * 420
        if a <= 0: continue
        d.rounded_rectangle((x0, y, x0 + 340, y + 400), 14, fill=(255, 255, 255, int(255 * a)), outline=(200, 192, 184, 255))
        if cols == 2:
            for c in range(2):
                for r_ in range(7):
                    d.rounded_rectangle((x0 + 24 + c * 152, y + 30 + r_ * 50, x0 + 152 + c * 152, y + 48 + r_ * 50), 5, fill=(200, 192, 184, int(255 * a)))
        else:
            for r_ in range(7):
                d.rounded_rectangle((x0 + 24, y + 30 + r_ * 50, x0 + 316 - (r_ * 31 % 90), y + 48 + r_ * 50), 5, fill=(200, 192, 184, int(255 * a)))
        lab, c = ("SCRAMBLED", PINK) if cols == 2 else ("PARSED", OK)
        k = eback(prog(t, .9 + i * .35, .3))
        if k > 0:
            if cols == 2:
                d.line((x0 + 20, y + 20, x0 + 320, y + 380), fill=PINK + (255,), width=9)
                d.line((x0 + 320, y + 20, x0 + 20, y + 380), fill=PINK + (255,), width=9)
            mono(d, (x0, y + 425), lab, 26, c, 255 * clamp(k))

def v_cta(im, d, t, dur, p):
    mono(d, (70, 330), p.get("kicker", "WANT TO CHECK YOURS?"), 26, PINK)
    big_lines(d, p["lines"], p.get("colors"), 380, 150, t)
    k = eo(prog(t, .5, .4))
    if p.get("sub") and k > 0:
        f = F("Inter-Bold.otf", 40)
        tracked(d, (74, 690), p["sub"], f, WHITE + (int(255 * k),), -1)
    ph, pd = phone()
    pd.text((70, 120), "HIRESUME.IN", font=F("mono", 26), fill=GREY + (255,))
    s = eo(prog(t, .3, 1.6)); v = int(p["from"] + (p["to"] - p["from"]) * s)
    col = PINK if v < 60 else OK
    cx, cy, rr = 300, 360, 170
    pd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(50, 46, 52, 255), width=24)
    pd.arc((cx - rr, cy - rr, cx + rr, cy + rr), -90, -90 + 3.6 * v, fill=col + (255,), width=24)
    fn = F("InterDisplay-Black.otf", 130); tw = pd.textlength(str(v), font=fn)
    pd.text((cx - tw / 2, cy - 85), str(v), font=fn, fill=WHITE + (255,))
    pd.text((cx - 70, cy + 60), "ATS SCORE", font=F("mono", 24), fill=GREY + (255,))
    b = eback(prog(t, 1.2, .4))
    if b > 0:
        pd.rounded_rectangle((90, 640, 510, 640 + 100 * clamp(b)), 50, fill=PINK + (255,))
        if b > .8:
            f = F("Inter-ExtraBold.otf", 38); txt = "Check free →"; tw = pd.textlength(txt, font=f)
            pd.text((300 - tw / 2, 666), txt, font=f, fill=WHITE + (255,))
    place_phone(im, ph, t, cy=1290, tilt=4, scale=.86)

PAPER = (248, 248, 250); LINE = (226, 226, 232); BLUEISH = (60, 110, 200)

def _kicker(d, t, p, y=330):
    if p.get("kicker"): mono(d, (70, y), p["kicker"], 28, PINK, 255 * eo(prog(t, 0, .25)))

def v_search(im, d, t, dur, p):
    """recruiter search: query types in, result rows drop in; optional 'you' row highlighted"""
    _kicker(d, t, p)
    x0, x1, y = 70, 1010, 390
    d.rounded_rectangle((x0, y, x1, y + 110), 55, fill=PAPER + (255,))
    d.ellipse((x0 + 38, y + 32, x0 + 78, y + 72), outline=GREY + (255,), width=6); d.line((x0 + 72, y + 66, x0 + 90, y + 84), fill=GREY + (255,), width=7)
    q = p["query"]; n = int(clamp((t - .1) / .9) * len(q)); f = F("Inter-SemiBold.otf", 44)
    d.text((x0 + 120, y + 30), q[:n], font=f, fill=INK + (255,))
    if 0 < n < len(q) and int(t * 4) % 2 == 0:
        cx = x0 + 120 + d.textlength(q[:n], font=f); d.rectangle((cx + 4, y + 30, cx + 10, y + 82), fill=PINK + (255,))
    rows = list(p["results"]); yi = p.get("you_index")
    if yi is not None: rows.insert(yi, ("YOU", p.get("you_headline", "")))
    ry = y + 150
    for i, (name, head) in enumerate(rows):
        is_you = name == "YOU"; st = p.get("you_at", 1.3) if is_you else 1.0 + i * .12
        k = eback(prog(t, st, .35)) if is_you else eo(prog(t, st, .3))
        if k <= 0: continue
        yy = ry + i * 150 + (1 - clamp(k)) * 30
        fill = (232, 255, 245) if is_you else PAPER
        d.rounded_rectangle((x0, yy, x1, yy + 130), 22, fill=fill + (int(255 * clamp(k)),), outline=(OK if is_you else LINE) + (int(255 * clamp(k)),), width=5 if is_you else 2)
        d.ellipse((x0 + 26, yy + 25, x0 + 106, yy + 105), fill=((150, 220, 190) if is_you else (205, 205, 214)) + (255,))
        d.text((x0 + 130, yy + 22), "You" if is_you else name, font=F("Inter-ExtraBold.otf", 38), fill=INK + (255,))
        d.text((x0 + 130, yy + 72), head, font=F("Inter-Medium.otf", 30), fill=(GREY if not is_you else (20, 120, 80)) + (255,))
    if p.get("badge"):
        k = eback(prog(t, p.get("badge_at", 2.0), .35))
        if k > 0:
            col = OK if p.get("badge_ok") else PINK; f2 = F("Inter-ExtraBold.otf", 44); tw = d.textlength(p["badge"], font=f2)
            by = ry + len(rows) * 150 + 20
            d.rounded_rectangle((W / 2 - tw / 2 - 40, by, W / 2 + tw / 2 + 40, by + 90), 45, fill=col + (int(255 * clamp(k)),))
            d.text((W / 2 - tw / 2, by + 18), p["badge"], font=f2, fill=(255, 255, 255, int(255 * clamp(k))))

def v_profile(im, d, t, dur, p):
    """generic profile card (no platform branding); morphs from 'before' to 'after' at p['morph_at']"""
    _kicker(d, t, p)
    x0, x1, y0 = 70, 1010, 390; k0 = eo(prog(t, 0, .35)); y0 += (1 - k0) * 30
    m = esm(prog(t, p.get("morph_at", 99), .6)); after = m > .5
    d.rounded_rectangle((x0, y0, x1, y0 + 1000), 30, fill=PAPER + (int(255 * k0),))
    d.rounded_rectangle((x0, y0, x1, y0 + 170), 30, fill=((60, 60, 80) if not after else (40, 150, 120)) + (int(255 * k0),))
    d.rectangle((x0, y0 + 140, x1, y0 + 170), fill=((60, 60, 80) if not after else (40, 150, 120)) + (int(255 * k0),))
    d.ellipse((x0 + 50, y0 + 90, x0 + 210, y0 + 250), fill=(205, 205, 214, 255), outline=PAPER + (255,), width=8)
    d.text((x0 + 50, y0 + 270), p.get("name", "Your Name"), font=F("Inter-ExtraBold.otf", 46), fill=INK + (255,))
    hb, ha = p["headline"], p.get("headline_after", p["headline"])
    fh = F("Inter-SemiBold.otf", 36)
    if not after:
        d.text((x0 + 50, y0 + 335), hb, font=fh, fill=GREY + (255,))
        if p.get("strike_at") is not None and t > p["strike_at"]:
            s = eo(prog(t, p["strike_at"], .4)); w = d.textlength(hb, font=fh); d.line((x0 + 48, y0 + 357, x0 + 50 + w * s, y0 + 357), fill=PINK + (255,), width=6)
    else:
        n = int(clamp((t - p["morph_at"] - .3) / 1.2) * len(ha)); lines = wrap(ha[:n], fh, 860, d)
        for j, ln in enumerate(lines[:2]): d.text((x0 + 50, y0 + 335 + j * 46), ln, font=fh, fill=INK + (255,))
    d.line((x0 + 50, y0 + 450, x1 - 50, y0 + 450), fill=LINE + (255,), width=3)
    mono(d, (x0 + 50, y0 + 480), "ABOUT", 22, GREY)
    if not after:
        d.text((x0 + 50, y0 + 520), p.get("about_before", "(empty)"), font=F("Inter-Medium.otf", 32), fill=(170, 170, 180, 255))
    else:
        for j, ln in enumerate(p.get("about_after", [])):
            kk = eo(prog(t, p["morph_at"] + 1.0 + j * .35, .3))
            d.text((x0 + 50, y0 + 520 + j * 48), ln, font=F("Inter-Medium.otf", 32), fill=INK + (int(255 * kk),))
    d.line((x0 + 50, y0 + 700, x1 - 50, y0 + 700), fill=LINE + (255,), width=3)
    mono(d, (x0 + 50, y0 + 730), "SKILLS RECRUITERS SEARCH", 22, GREY)
    cx, cy = x0 + 50, y0 + 780; fc = F("Inter-Bold.otf", 32)
    for j, kw in enumerate(p.get("keywords", [])):
        kk = eback(prog(t, (p["morph_at"] + 1.8 + j * .2) if after else (.6 + j * .15), .3))
        if kk <= 0: continue
        w = d.textlength(kw, font=fc) + 50
        if cx + w > x1 - 50: cx, cy = x0 + 50, cy + 80
        if after:
            d.rounded_rectangle((cx, cy, cx + w, cy + 62), 31, fill=(220, 250, 238, int(255 * clamp(kk))), outline=OK + (int(255 * clamp(kk)),), width=3)
            d.text((cx + 25, cy + 12), kw, font=fc, fill=(20, 120, 80, int(255 * clamp(kk))))
        else:
            d.rounded_rectangle((cx, cy, cx + w, cy + 62), 31, outline=(200, 200, 210, int(255 * clamp(kk))), width=3)
            d.text((cx + 25, cy + 12), kw, font=fc, fill=(190, 190, 200, int(255 * clamp(kk))))
            d.line((cx + 15, cy + 31, cx + w - 15, cy + 31), fill=PINK + (int(220 * clamp(kk)),), width=4)
        cx += w + 16
    if p.get("badge"):
        k = eback(prog(t, p.get("badge_at", 2), .35))
        if k > 0:
            col = OK if after else PINK; f2 = F("Inter-ExtraBold.otf", 40); tw = d.textlength(p["badge"], font=f2)
            d.rounded_rectangle((x1 - tw - 90, y0 + 190, x1 - 30, y0 + 270), 40, fill=col + (int(255 * clamp(k)),))
            d.text((x1 - tw - 60, y0 + 205), p["badge"], font=f2, fill=(255, 255, 255, int(255 * clamp(k))))

def v_offer(im, d, t, dur, p):
    _kicker(d, t, p)
    x0, x1, y0 = 70, 1010, 390; k0 = eo(prog(t, 0, .35)); y0 += (1 - k0) * 30
    d.rounded_rectangle((x0 + 8, y0 + 14, x1 + 8, y0 + 1000), 30, fill=(0, 0, 0, 120))
    d.rounded_rectangle((x0, y0, x1, y0 + 986), 30, fill=CREAM + (int(255 * k0),))
    two_tone(d, (x0 + 50, y0 + 50), p["title_a"], p["title_b"], 86, t)
    dy = 0
    if p.get("price_old"):
        ko = eo(prog(t, p.get("price_at", .5) - .3, .3)); fo = F("Inter-Bold.otf", 44)
        d.text((x0 + 52, y0 + 262), p["price_old"], font=fo, fill=GREY + (int(255 * ko),))
        so = eo(prog(t, p.get("price_at", .5), .35)); wo = d.textlength(p["price_old"], font=fo)
        if so > 0: d.line((x0 + 48, y0 + 290, x0 + 52 + wo * so, y0 + 290), fill=PINK + (255,), width=6)
        dy = 92
    pk = eback(prog(t, p.get("price_at", .5) + (.4 if p.get("price_old") else 0), .4))
    if pk > 0:
        fp = F("InterDisplay-Black.otf", 120); d.text((x0 + 50, y0 + 250 + dy), p["price"], font=fp, fill=PINK + (int(255 * clamp(pk)),))
        if p.get("price_alt"): d.text((x0 + 56, y0 + 390 + dy), p["price_alt"], font=F("Inter-Bold.otf", 36), fill=INK + (int(255 * clamp(pk)),))
    for j, it in enumerate(p["items"]):
        kk = eo(prog(t, p.get("items_at", 1.0) + j * .3, .3)); yy = y0 + 480 + dy + j * 92
        if kk <= 0: continue
        d.ellipse((x0 + 50, yy + 4, x0 + 98, yy + 52), fill=OK + (int(255 * kk),))
        d.line([(x0 + 62, yy + 28), (x0 + 72, yy + 40), (x0 + 88, yy + 16)], fill=(255, 255, 255, int(255 * kk)), width=6)
        d.text((x0 + 125, yy + 2), it, font=F("Inter-SemiBold.otf", 42), fill=INK + (int(255 * kk),))

VIS = dict(search=v_search, profile=v_profile, offer=v_offer, big=v_big, slam=v_slam, phone_ats=v_phone_ats, guide_list=v_guide_list,
           step_title=v_step_title, step_keywords=v_step_keywords, step_rewrite=v_step_rewrite, step_format=v_step_format, cta=v_cta)

def caption(d, words, idx):
    if idx < 0: return
    cs = (idx // 4) * 4; chunk = words[cs:cs + 4]
    f = F("Inter-ExtraBold.otf", 46); sp = d.textlength(" ", font=f)
    ws = [d.textlength(w, font=f) for w in chunk]; tot = sum(ws) + sp * (len(chunk) - 1)
    x = (W - tot) / 2; y = 1560
    for i, w in enumerate(chunk):
        d.text((x + 2, y + 3), w, font=f, fill=(0, 0, 0, 160))
        d.text((x, y), w, font=f, fill=(PINK if cs + i == idx else WHITE) + (255,))
        x += ws[i] + sp

def sfx_events(beats):
    """Map each beat's visual animation schedule to sound cues (times match the v_* functions)."""
    ev = []
    for i, bt in enumerate(beats):
        s, v, p = bt["start"], bt["b"]["v"], bt["b"].get("p", {})
        if i > 0 and v != "slam": ev.append((s - .12, "whoosh", .8))
        if v == "slam": ev.append((s, "impact", 1.0))
        elif v == "big":
            for j in range(len(p.get("lines", []))): ev.append((s + j * .12, "pop", .5, {"freq": 700 + 120 * j}))
        elif v == "phone_ats":
            for j in range(12): ev.append((s + .2 + j * .08, "tick", .8))
            for j in range(len(p.get("keywords", []))): ev.append((s + .5 + j * .12, "pop", .55, {"freq": 650 if not p["keywords"][j][1] else 1100}))
        elif v == "guide_list":
            for j in range(len(p.get("items", []))): ev.append((s + .5 + j * .3, "pop", .6, {"freq": 800 + 150 * j}))
        elif v == "step_title":
            ev += [(s + .4, "pop", .5), (s + .7, "pop", .5, {"freq": 1100}), (s + 1.1, "swish", 1.0), (s + 1.5, "pop", .7, {"freq": 1300})]
        elif v == "search":
            for j in range(12): ev.append((s + .1 + j * .075, "tick", .5))
            for j in range(len(p.get("results", []))): ev.append((s + 1.0 + j * .12, "pop", .35, {"freq": 700}))
            if p.get("you_index") is not None: ev.append((s + p.get("you_at", 1.3), "ding", .8))
            if p.get("badge"): ev.append((s + p.get("badge_at", 2.0), "pop", .7, {"freq": 1300 if p.get("badge_ok") else 450}))
        elif v == "profile":
            if p.get("strike_at") is not None: ev.append((s + p["strike_at"], "swish", .9))
            if p.get("morph_at") is not None: ev += [(s + p["morph_at"], "whoosh", .8), (s + p["morph_at"] + 1.8, "ding", .6)]
            if p.get("badge"): ev.append((s + p.get("badge_at", 2), "pop", .7, {"freq": 1250}))
        elif v == "offer":
            ev.append((s + p.get("price_at", .5), "impact", .7))
            for j in range(len(p.get("items", []))): ev.append((s + p.get("items_at", 1.0) + j * .3, "pop", .55, {"freq": 1000 + 120 * j}))
        elif v == "step_rewrite":
            ev += [(s + .3, "pop", .5, {"freq": 650}), (s + .8, "swish", 1.0), (s + 1.3, "pop", .7, {"freq": 1250})]
        elif v == "step_keywords":
            for j, (_, good) in enumerate(p.get("pairs", [])): ev.append((s + .4 + j * .25, "pop", .6, {"freq": 1150 if good else 600}))
        elif v == "step_format":
            ev += [(s + .4, "pop", .5), (s + .75, "pop", .5, {"freq": 1100}), (s + .9, "swish", 1.0), (s + 1.25, "pop", .6, {"freq": 1300})]
        elif v == "cta":
            ev.append((s - .7, "riser", .9))
            for j in range(16): ev.append((s + .3 + j * .09, "tick", .7))
            ev.append((s + 1.25, "ding", 1.0))
    return ev

def main(spec_path, out):
    spec = json.load(open(spec_path))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from music import make_track, duck_mix
    k = Kokoro(os.path.join(TTS_DIR, "kokoro.onnx"), os.path.join(TTS_DIR, "voices.bin"))
    voice, speed = spec.get("voice", "am_michael"), spec.get("speed", 1.08)
    sr, audio, beats, T = 24000, [], [], 0.0
    for b in spec["beats"]:
        s, sr = k.create(b.get("tts", b["vo"]), voice=voice, speed=b.get("speed", speed), lang="en-us")
        nz = np.nonzero(np.abs(s) > 0.01)[0]
        if len(nz): s = s[max(0, nz[0] - 600): nz[-1] + 1200]  # trim silence for snappy cuts
        pad = b.get("pad", 0.1)
        seg = np.concatenate([s, np.zeros(int(pad * sr))]); dur = len(seg) / sr
        words = b["vo"].split(); speech = len(s) / sr
        wts = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 2 for w in words])
        beats.append(dict(b=b, start=T, dur=dur, words=words,
                          ws=[T + speech * wts[i] / wts[-1] for i in range(len(words))]))
        audio.append(seg); T += dur
    tail = spec.get("tail", 0.3); audio.append(np.zeros(int(tail * sr))); beats[-1]["dur"] += tail; T += tail
    vt = np.concatenate(audio)
    mus = make_track(len(vt) / sr + .1, sr, bpm=spec.get("bpm", 100), seed=spec.get("music_seed", 0))
    vt = duck_mix(vt, mus, sr, bed=spec.get("music_bed", .09), ducked=spec.get("music_ducked", .03))
    if spec.get("sfx", True):
        import sfx
        fx = sfx.render(sfx_events(beats), len(vt) / sr)
        vt = vt + fx[:len(vt)] * spec.get("sfx_gain", 0.55)
        vt = vt / max(1.0, np.max(np.abs(vt)) / 0.97)
    wav = out + ".wav"; sf.write(wav, vt.astype(np.float32), sr)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000",
                           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    handle = spec.get("handle", "@hiresume.ai")
    for fi in range(int(T * FPS) + 1):
        tg = fi / FPS
        bt = next((x for x in beats if x["start"] <= tg < x["start"] + x["dur"]), beats[-1])
        im = background(tg, handle)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        tl = tg - bt["start"]
        if bt is beats[0]: tl += spec.get("hook_offset", 0.9)  # hook fully visible on frame 0 (scroll-stop + cover)
        VIS[bt["b"]["v"]](layer, ld, tl, bt["dur"], bt["b"].get("p", {}))
        im.alpha_composite(layer)
        idx = max([i for i, s in enumerate(bt["ws"]) if tg >= s], default=-1)
        if spec.get("captions", True): caption(ImageDraw.Draw(im), bt["words"], idx)
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav)
    print(f"{out}: {T:.1f}s, {len(beats)} beats")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
