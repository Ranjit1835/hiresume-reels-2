"""Hiresume 'pulse' reel engine: story-ad style (modeled on a reference ad Ranjith shared 2026-12-02).
Full-screen colour switching per beat (dark / light / violet / pink), segmented story bar on top,
huge 'VERB.' words with timestamps, rolling counters, product-UI cards, glitch-slice cuts,
strike-through reframe, stacked closing lines, gradient wordmark end card with a pill button.

Usage: python3 engine_pulse.py spec.json out.mp4
Spec: {"handle": "hiresume.in", "label": "FOR JOB SEEKERS", "voice": "am_michael", "speed": 1.08, "music_seed": 5,
       "captions": false,
       "beats": [{"vo": "...", "tts": "...", "v": "<visual>", "bg": "dark|light|violet|pink", "p": {...}, "pad": 0.1, "min": 0.9}]}
Visuals: inbox (scroll-stopping hook), hook, word, counter, rows, chat, shortlist, strike, stack, end, fixnow (urgent closing card)   (see docstrings below)
Music/SFX levels and hook_offset/tail behave exactly like engine_noir.py.
"""
import json, sys, subprocess, os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import soundfile as sf

W, H, FPS = 1080, 1920, 30
TTS_DIR = os.path.expanduser("~/tts")
ID = "/usr/share/fonts/opentype/inter/"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
_fc = {}
def F(name, size):
    k = (name, int(size))
    if k not in _fc: _fc[k] = ImageFont.truetype(MONO if name == "mono" else ID + name, int(size))
    return _fc[k]

WHITE = (250, 248, 255); INK = (22, 16, 40); PINK = (255, 61, 139); VIO = (139, 92, 246); OK = (34, 197, 120)
GA, GB = (150, 96, 255), (255, 61, 139)          # accent gradient: violet -> hiresume pink
THEMES = {
    #        top colour        bottom colour     text   accent  muted             card fill            card text
    "dark":   ((15, 10, 30),   (26, 14, 52),    WHITE, "grad", (150, 140, 185),  (38, 30, 70, 255),   WHITE),
    "light":  ((250, 248, 255), (234, 228, 250), INK,   "grad", (120, 112, 150),  (255, 255, 255, 255), INK),
    "violet": ((104, 52, 236), (150, 72, 250),  WHITE, WHITE,  (225, 215, 255),  (255, 255, 255, 40),  WHITE),
    "pink":   ((246, 56, 196), (255, 70, 150),  WHITE, WHITE,  (255, 220, 240),  (255, 255, 255, 46),  WHITE),
}

def clamp(x, a=0, b=1): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 4
def eback(x):
    x = clamp(x); c1 = 1.4; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def prog(t, s, d): return clamp((t - s) / d)

def tlen(d, text, font, tr): return sum(d.textlength(c, font=font) for c in text) + tr * max(0, len(text) - 1)
def tracked(d, xy, text, font, fill, tr=-4):
    x, y = xy
    for c in text:
        d.text((x, y), c, font=font, fill=fill); x += d.textlength(c, font=font) + tr
    return x
def mono(d, xy, text, size=22, fill=PINK, a=255, tr=4, center=False):
    f = F("mono", size); text = text.upper(); x, y = xy
    if center: x = x - tlen(d, text, f, tr) / 2
    tracked(d, (x, y), text, f, tuple(fill[:3]) + (int(a),), tr)
def wrap(text, font, maxw, d, tr=0):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if tlen(d, t, font, tr) <= maxw or not cur: cur = t
        else: out.append(cur); cur = w
    if cur: out.append(cur)
    return out
def fit(d, text, name, size, maxw, trk=-.04):
    while size > 30 and tlen(d, text, F(name, size), size * trk) > maxw: size -= 4
    return size

_GRAD = {}
def grad_strip(w, h):
    k = (w, h)
    if k not in _GRAD:
        x = np.linspace(0, 1, max(w, 1))[None, :, None]
        g = np.array(GA)[None, None, :] * (1 - x) + np.array(GB)[None, None, :] * x
        _GRAD[k] = Image.fromarray(np.repeat(g, h, 0).astype(np.uint8)).convert("RGBA")
    return _GRAD[k]

def text(layer, d, xy, s, font, fill, a=1.0, tr=-4, center=False):
    """fill = rgb tuple or 'grad' (violet->pink gradient across the text)."""
    x, y = xy; w = tlen(d, s, font, tr)
    if center: x = x - w / 2
    if a <= 0: return w
    if fill == "grad":
        asc, desc = font.getmetrics(); h = asc + desc + 10
        m = Image.new("L", (int(w) + 20, h), 0); tracked(ImageDraw.Draw(m), (10, 0), s, font, int(255 * clamp(a)), tr)
        g = grad_strip(int(w) + 20, h).copy(); g.putalpha(m); layer.alpha_composite(g, (int(x) - 10, int(y)))
    else:
        tracked(d, (x, y), s, font, tuple(fill[:3]) + (int(255 * clamp(a)),), tr)
    return w

def acc(th, alt=False): return th[3] if not alt else th[2]

# ---------- backgrounds ----------
rng = np.random.default_rng(7)
GRAIN = [Image.fromarray(np.dstack([np.full((H // 2, W // 2), 255, np.uint8)] * 3 +
         [rng.integers(0, 12, (H // 2, W // 2), dtype=np.uint8)])).resize((W, H)) for _ in range(3)]
_BG = {}
def bg_image(name):
    if name not in _BG:
        top, bot = np.array(THEMES[name][0], float), np.array(THEMES[name][1], float)
        y = np.linspace(0, 1, H)[:, None, None]; x = np.linspace(0, 1, W)[None, :, None]
        g = top * (1 - y) + bot * y
        glow = np.exp(-(((x - .75) / .45) ** 2 + ((y - .22) / .22) ** 2))
        g = g + glow * (18 if name in ("dark",) else 10)
        _BG[name] = Image.fromarray(np.clip(np.broadcast_to(g, (H, W, 3)), 0, 255).astype(np.uint8)).convert("RGBA")
    return _BG[name]

def chrome(im, d, th, idx, n, frac, spec, sample=False):
    x0, x1, y = 56, W - 56, 64; gap = 8; seg = (x1 - x0 - gap * (n - 1)) / n
    tc = th[2]
    for i in range(n):
        sx = x0 + i * (seg + gap)
        d.rounded_rectangle((sx, y, sx + seg, y + 6), 3, fill=tuple(tc[:3]) + (70,))
        f = 1 if i < idx else (frac if i == idx else 0)
        if f > 0: d.rounded_rectangle((sx, y, sx + max(6, seg * f), y + 6), 3, fill=tuple(tc[:3]) + (235,))
    wm = spec.get("handle", "hiresume.in")
    text(im, d, (56, 96), wm, F("Inter-ExtraBold.otf", 32), "grad" if th[3] == "grad" else WHITE, 1, -1)
    mono(d, (W / 2 + 40, 106), spec.get("label", "FOR JOB SEEKERS"), 19, th[4], 230, 4, center=True)
    if sample: mono(d, (W - 56 - 150, 140), "SAMPLE DATA", 16, th[4], 200, 3)

# ---------- visuals ----------
def v_hook(im, d, t, dur, p, th):
    """lines: [..], accent: [indexes drawn in accent], size (auto-fit), y (top), kicker (mono)"""
    lines = p["lines"]; size = p.get("size", 104); y = p.get("y", 700)
    size = min(fit(d, ln, "InterDisplay-ExtraBold.otf", size, 900) for ln in lines)
    if p.get("kicker"): mono(d, (W / 2, y - 70), p["kicker"], 24, th[4] if th[3] != "grad" else PINK, 255 * eo(prog(t, 0, .2)), center=True)
    for i, ln in enumerate(lines):
        k = eo(prog(t, i * p.get("stagger", .28), .35))
        if k <= 0: continue
        f = F("InterDisplay-ExtraBold.otf", size)
        col = acc(th) if i in p.get("accent", [len(lines) - 1]) else th[2]
        text(im, d, (W / 2, y + i * size * 1.12 + 30 * (1 - k)), ln, f, col, k, -size * .03, center=True)

def v_word(im, d, t, dur, p, th):
    """word ('MATCHED.'), sub (mono timestamp), note (small line), color: 'text'|'accent', size"""
    w = p["word"]; size = fit(d, w, "InterDisplay-Black.otf", p.get("size", 170), 940, -.035)
    k = eback(prog(t, 0, .3)); s2 = size * (.88 + .12 * k); f = F("InterDisplay-Black.otf", s2)
    y = p.get("y", 800) - s2 / 2
    col = acc(th) if p.get("color", "text") == "accent" else th[2]
    text(im, d, (W / 2, y), w, f, col, clamp(k), -s2 * .035, center=True)
    if p.get("sub"):
        mono(d, (W / 2, y + size * 1.25), p["sub"], 26, th[2] if th[3] != "grad" else th[4], 255 * eo(prog(t, .25, .3)), 5, center=True)
    if p.get("note"):
        a = eo(prog(t, .45, .3)); f2 = F("Inter-SemiBold.otf", 40)
        for j, ln in enumerate(wrap(p["note"], f2, 820, d)):
            text(im, d, (W / 2, y + size * 1.25 + 70 + j * 52), ln, f2, th[4], a, 0, center=True)

def fmtnum(v, p): return p.get("prefix", "") + f"{int(round(v)):,}" + p.get("suffix", "")

def v_counter(im, d, t, dur, p, th):
    """caption, from, to, prefix/suffix, after: [line_a, line_b] shown at after_at"""
    f1 = F("Inter-SemiBold.otf", 44)
    text(im, d, (W / 2, 560), p.get("caption", ""), f1, th[2], eo(prog(t, 0, .25)), 0, center=True)
    s = eo(prog(t, .1, p.get("count_dur", 1.3))); v = p.get("from", 0) + (p["to"] - p.get("from", 0)) * s
    f = F("InterDisplay-Black.otf", 210)
    text(im, d, (W / 2, 640), fmtnum(v, p), f, th[2], 1, -6, center=True)
    bw = 420; d.rounded_rectangle((W / 2 - bw / 2, 900, W / 2 + bw / 2, 908), 4, fill=tuple(th[4][:3]) + (90,))
    if s > 0:
        g = grad_strip(int(bw * s) + 1, 8).copy(); im.alpha_composite(g, (int(W / 2 - bw / 2), 900))
    aft = p.get("after")
    if aft:
        at = p.get("after_at", 1.5); f2 = F("InterDisplay-ExtraBold.otf", 78)
        for j, ln in enumerate(aft):
            a = eo(prog(t, at + j * .25, .3))
            text(im, d, (W / 2, 980 + j * 92 + 20 * (1 - a)), ln, f2, th[2] if j == 0 else acc(th), a, -2, center=True)

def title_block(im, d, t, p, th, y=380):
    w = p["title"]; size = fit(d, w, "InterDisplay-Black.otf", p.get("size", 124), 930, -.035)
    k = eback(prog(t, 0, .3))
    text(im, d, (W / 2, y), w, F("InterDisplay-Black.otf", size * (.9 + .1 * k)), acc(th), clamp(k), -size * .035, center=True)
    y += size * 1.12
    if p.get("num") is not None:
        s = eo(prog(t, .1, .9)); v = p.get("num_from", 0) + (p["num"] - p.get("num_from", 0)) * s
        text(im, d, (W / 2, y), fmtnum(v, p), F("InterDisplay-Black.otf", 120), th[2], 1, -3, center=True); y += 140
    if p.get("sub"):
        mono(d, (W / 2, y), p["sub"], 20, th[4], 255 * eo(prog(t, .2, .3)), 4, center=True); y += 50
    return y + 20

def v_rows(im, d, t, dur, p, th):
    """title ('MATCHED.'), num (counts up, optional), sub (mono), rows: [[label, small, value, good?]]"""
    y = title_block(im, d, t, p, th)
    for i, r in enumerate(p["rows"]):
        k = eo(prog(t, p.get("rows_at", .45) + i * .18, .3))
        if k <= 0: continue
        yy = y + i * 116 + 30 * (1 - k); x0, x1 = 110, W - 110
        d.rounded_rectangle((x0, yy, x1, yy + 100), 20, fill=tuple(th[5][:3]) + (int(th[5][3] * k),))
        f = F("Inter-Bold.otf", 36); text(im, d, (x0 + 34, yy + (16 if len(r) > 1 and r[1] else 30)), r[0], f, th[6], k, -.5)
        if len(r) > 1 and r[1]: text(im, d, (x0 + 34, yy + 60), r[1], F("Inter-Medium.otf", 22), th[4], k, 0)
        if len(r) > 2 and r[2]:
            good = r[3] if len(r) > 3 else True
            col = (OK if good else PINK) if th[3] == "grad" else WHITE
            fv = F("Inter-ExtraBold.otf", 34); wv = tlen(d, r[2], fv, 0)
            text(im, d, (x1 - 34 - wv, yy + 30), r[2], fv, col, k, 0)

def bubble(im, d, x, y, s, mine, k, th, maxw=640):
    f = F("Inter-SemiBold.otf", 32); lines = wrap(s, f, maxw - 60, d)
    w = max(tlen(d, ln, f, 0) for ln in lines) + 56; h = len(lines) * 42 + 34
    if mine: x = W - 110 - w
    fill = (22, 160, 110, 255) if mine else (255, 255, 255, 255); tc = WHITE if mine else INK
    d.rounded_rectangle((x, y, x + w, y + h), 26, fill=fill[:3] + (int(255 * k),))
    for j, ln in enumerate(lines): text(im, d, (x + 28, y + 16 + j * 42), ln, f, tc, k, 0)
    return h

def v_chat(im, d, t, dur, p, th):
    """title, sub, msgs: [["me"|"them", text]], badge (pill at the end)"""
    y = title_block(im, d, t, p, th)
    for i, (who, s) in enumerate(p["msgs"]):
        k = eo(prog(t, .4 + i * .3, .25))
        if k <= 0: break
        y += bubble(im, d, 110, y + 20 * (1 - k), s, who == "me", k, th) + 22
    if p.get("badge"):
        k = eback(prog(t, .4 + len(p["msgs"]) * .3 + .1, .35))
        if k > 0:
            f = F("Inter-ExtraBold.otf", 34); w = tlen(d, p["badge"], f, 0) + 80
            d.rounded_rectangle((W / 2 - w / 2, y + 30, W / 2 + w / 2, y + 112), 41, fill=(255, 255, 255, int(255 * clamp(k))))
            text(im, d, (W / 2, y + 52), p["badge"], f, VIO, clamp(k), 0, center=True)

def v_shortlist(im, d, t, dur, p, th):
    """title, rows: [[name, value]], toast (text), toast_sub"""
    y = title_block(im, d, t, p, th)
    for i, (nm, val) in enumerate(p["rows"]):
        k = eo(prog(t, .35 + i * .22, .3))
        if k <= 0: continue
        yy = y + i * 104 + 24 * (1 - k)
        d.rounded_rectangle((120, yy, W - 120, yy + 88), 18, fill=(255, 255, 255, int(255 * k)), outline=(225, 218, 245, int(255 * k)), width=2)
        d.ellipse((146, yy + 22, 190, yy + 66), fill=VIO + (int(255 * k),))
        ini = "".join(w[0] for w in nm.split()[:2]).upper()
        text(im, d, (168, yy + 30), ini, F("Inter-Bold.otf", 20), WHITE, k, 0, center=True)
        text(im, d, (210, yy + 26), nm, F("Inter-Bold.otf", 32), INK, k, 0)
        fv = F("Inter-ExtraBold.otf", 32); wv = tlen(d, val, fv, 0)
        text(im, d, (W - 150 - wv, yy + 26), val, fv, VIO, k, 0)
    if p.get("toast"):
        ty = y + len(p["rows"]) * 104 + 40; k = eback(prog(t, .35 + len(p["rows"]) * .22 + .2, .35))
        if k > 0:
            a = clamp(k); d.rounded_rectangle((140, ty, W - 140, ty + 118), 20, fill=(255, 255, 255, int(255 * a)), outline=(210, 200, 240, int(255 * a)), width=2)
            d.ellipse((170, ty + 34, 220, ty + 84), fill=OK + (int(255 * a),))
            d.line((182, ty + 60, 193, ty + 71, 210, ty + 48), fill=(255, 255, 255, int(255 * a)), width=6)
            text(im, d, (240, ty + 26), p["toast"], F("Inter-Bold.otf", 32), INK, a, 0)
            if p.get("toast_sub"): text(im, d, (240, ty + 70), p["toast_sub"], F("Inter-Medium.otf", 22), (120, 112, 150), a, 0)

def v_strike(im, d, t, dur, p, th):
    """old (gets struck), new (accent, appears), sub"""
    y = p.get("y", 760)
    fo = F("InterDisplay-ExtraBold.otf", fit(d, p["old"], "InterDisplay-ExtraBold.otf", 104, 900))
    wo = text(im, d, (W / 2, y), p["old"], fo, th[4], eo(prog(t, 0, .25)), -3, center=True)
    s = eo(prog(t, .45, .35))
    if s > 0: d.line((W / 2 - wo / 2 - 10, y + fo.size * .58, W / 2 - wo / 2 - 10 + (wo + 20) * s, y + fo.size * .58), fill=PINK + (255,), width=10)
    k = eo(prog(t, .9, .35))
    fn = F("InterDisplay-ExtraBold.otf", fit(d, p["new"], "InterDisplay-ExtraBold.otf", 96, 900))
    text(im, d, (W / 2, y + 160 + 25 * (1 - k)), p["new"], fn, acc(th), k, -3, center=True)
    if p.get("sub"):
        f = F("Inter-Medium.otf", 34); a = eo(prog(t, 1.25, .3))
        for j, ln in enumerate(wrap(p["sub"], f, 760, d)):
            text(im, d, (W / 2, y + 300 + j * 46), ln, f, th[4], a, 0, center=True)

def v_stack(im, d, t, dur, p, th):
    """lines: [[text, 'w'|'a'], ...] revealed one by one (left aligned, like a typed list)"""
    lines = p["lines"]; size = p.get("size", 118)
    size = min(fit(d, s, "InterDisplay-Black.otf", size, 900) for s, _ in lines)
    step = p.get("step", min(.45, dur * .7 / max(1, len(lines))))
    y = p.get("y", 680)
    for i, (s, st) in enumerate(lines):
        k = eo(prog(t, i * step, .22))
        if k <= 0: break
        text(im, d, (100 + 20 * (1 - k), y + i * size * 1.02), s, F("InterDisplay-Black.otf", size), acc(th) if st == "a" else th[2], k, -size * .03)

def v_end(im, d, t, dur, p, th):
    """wordmark, tagline, label (mono), line_a, line_b, button"""
    cy = 680
    for j in range(2):
        r = 180 + 260 * eo(prog(t, j * .3, 1.4)); a = int(90 * (1 - prog(t, j * .3, 1.6)))
        if a > 0: d.ellipse((W / 2 - r, cy + 70 - r, W / 2 + r, cy + 70 + r), outline=tuple(th[4][:3]) + (a,), width=3)
    k = eback(prog(t, 0, .4)); f = F("InterDisplay-ExtraBold.otf", 150 * (.9 + .1 * k))
    text(im, d, (W / 2, cy), p.get("wordmark", "hiresume.in"), f, acc(th), clamp(k), -4, center=True)
    a = eo(prog(t, .35, .3))
    if p.get("tagline"): text(im, d, (W / 2, cy + 190), p["tagline"], F("Inter-Medium.otf", 32), th[4], a, 0, center=True)
    if p.get("label"): mono(d, (W / 2, cy + 280), p["label"], 22, VIO if th[3] == "grad" else WHITE, 255 * a, 5, center=True)
    b = eo(prog(t, .55, .3)); f2 = F("Inter-ExtraBold.otf", 50)
    if p.get("line_a"): text(im, d, (W / 2, cy + 330), p["line_a"], f2, th[2], b, -1, center=True)
    if p.get("line_b"): text(im, d, (W / 2, cy + 392), p["line_b"], f2, acc(th), b, -1, center=True)
    c = eback(prog(t, .8, .35))
    if c > 0 and p.get("button"):
        fb = F("Inter-ExtraBold.otf", 36); bw = tlen(d, p["button"], fb, 0) + 110; by = cy + 500
        g = grad_strip(int(bw), 92).copy(); m = Image.new("L", (int(bw), 92), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, int(bw) - 1, 91), 46, fill=int(255 * clamp(c)))
        g.putalpha(m); im.alpha_composite(g, (int(W / 2 - bw / 2), by))
        text(im, d, (W / 2, by + 24), p["button"], fb, WHITE, clamp(c), 0, center=True)

def cue(p, word, after=-1, default=1.0):
    """start time (s, beat-relative) of the first VO word matching `word` after word index `after`"""
    ws, words = p.get("_ws", []), p.get("_words", [])
    for i, w in enumerate(words):
        if i > after and re.sub(r"\W", "", w).lower() == word.lower(): return ws[i], i
    return default, after

def v_fixnow(im, d, t, dur, p, th):
    """Urgent closing card. label (mono), line_a ('Fix your resume'), line_b ('now.'), checks: [[cue_word, text], ...]
    (each check pops in when the VO says cue_word), button, wordmark. Stopwatch hand spins; button pulses."""
    white = th[3] != "grad"; fg = th[2]
    # stopwatch
    cx, cy, r = W / 2, 360, 54; a = eo(prog(t, 0, .25))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=tuple(fg[:3]) + (int(255 * a),), width=8)
    d.rounded_rectangle((cx - 16, cy - r - 26, cx + 16, cy - r - 8), 6, fill=tuple(fg[:3]) + (int(255 * a),))
    ang = t * 2 * np.pi * (.6 + .5 * t)
    d.line((cx, cy, cx + (r - 16) * np.sin(ang), cy - (r - 16) * np.cos(ang)), fill=tuple(fg[:3]) + (int(255 * a),), width=8)
    d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=tuple(fg[:3]) + (int(255 * a),))
    if p.get("label"): mono(d, (W / 2, 450), p["label"], 22, fg if white else VIO, 255 * a, 5, center=True)
    k = eo(prog(t, 0, .3)); f1 = F("InterDisplay-ExtraBold.otf", fit(d, p.get("line_a", "Fix your resume"), "InterDisplay-ExtraBold.otf", 104, 920))
    text(im, d, (W / 2, 510 + 20 * (1 - k)), p.get("line_a", "Fix your resume"), f1, fg, k, -3, center=True)
    t_now, _ = cue(p, p.get("now_cue", "now"), default=.5)
    kn = eback(prog(t, t_now - .05, .3))
    if kn > 0:
        pulse = 1 + .03 * np.sin(max(0, t - t_now - .4) * 2 * np.pi * 2.2) if t > t_now + .4 else 1
        sz = 230 * (.8 + .2 * kn) * pulse; f2 = F("InterDisplay-Black.otf", sz)
        text(im, d, (W / 2, 735 - sz / 2), p.get("line_b", "now."), f2, acc(th) if not white else fg, clamp(kn), -sz * .04, center=True)
    after = -1; y = 980
    for j, (cw, ctext) in enumerate(p.get("checks", [])):
        tc, after = cue(p, cw, after, default=1.2 + j * 1.2)
        kc = eback(prog(t, tc - .05, .3))
        if kc > 0:
            ac = clamp(kc); f = F("Inter-Bold.otf", 38); w = tlen(d, ctext, f, 0) + 150; x0 = W / 2 - w / 2; yy = y + j * 112
            d.rounded_rectangle((x0, yy, x0 + w, yy + 92), 46, fill=(255, 255, 255, int(255 * ac)))
            d.ellipse((x0 + 22, yy + 20, x0 + 74, yy + 72), fill=OK + (int(255 * ac),))
            d.line((x0 + 35, yy + 47, x0 + 45, yy + 58, x0 + 62, yy + 35), fill=(255, 255, 255, int(255 * ac)), width=6)
            text(im, d, (x0 + 96, yy + 22), ctext, f, INK, ac, 0)
    tb = p.get("button_at", max(1.0, dur - 1.6))
    c = eback(prog(t, tb, .3))
    if c > 0 and p.get("button"):
        pulse = 1 + .05 * max(0, np.sin(max(0, t - tb - .3) * 2 * np.pi * 2.5))
        fb = F("Inter-ExtraBold.otf", 46 * pulse); bw = (tlen(d, p["button"], fb, 0) + 130); bh = 112 * pulse; by = 1250 - bh / 2 + 56
        if white:
            d.rounded_rectangle((W / 2 - bw / 2, by, W / 2 + bw / 2, by + bh), bh / 2, fill=(255, 255, 255, int(255 * clamp(c))))
            text(im, d, (W / 2, by + bh / 2 - 30 * pulse), p["button"], fb, PINK, clamp(c), 0, center=True)
        else:
            g = grad_strip(int(bw), int(bh)).copy(); m = Image.new("L", (int(bw), int(bh)), 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, int(bw) - 1, int(bh) - 1), int(bh / 2), fill=int(255 * clamp(c)))
            g.putalpha(m); im.alpha_composite(g, (int(W / 2 - bw / 2), int(by)))
            text(im, d, (W / 2, by + bh / 2 - 30 * pulse), p["button"], fb, WHITE, clamp(c), 0, center=True)
        text(im, d, (W / 2, 1400), p.get("wordmark", "hiresume.in"), F("Inter-ExtraBold.otf", 40), fg if white else "grad", clamp(c), -1, center=True)

INBOX_ROWS = [["Talent Team", "Unfortunately, we've decided to move…"], ["Recruiting", "Thank you for applying. After careful…"],
              ["Careers", "We regret to inform you that…"], ["Hiring Team", "We've chosen other candidates whose…"],
              ["HR Department", "Your application was not selected…"], ["People Team", "Unfortunately, the position has…"]]
AV = [(139, 92, 246), (255, 61, 139), (56, 189, 248), (34, 197, 120), (251, 146, 60), (236, 72, 153)]

def v_inbox(im, d, t, dur, p, th):
    """Scroll-stopping hook: rejection emails keep landing in an inbox (newest slides in on top) while a counter climbs.
    title ('REJECTED.'), kicker (mono), count_from, count_label, every (s between emails), rows: [[sender, subject]]"""
    every = p.get("every", .17); rows = p.get("rows", INBOX_ROWS)
    n = int(t / every) + 1; frac = eo((t % every) / (every * .7))
    # title + live counter
    if p.get("kicker"): mono(d, (W / 2, 250), p["kicker"], 22, PINK, 255, 5, center=True)
    f = F("InterDisplay-Black.otf", fit(d, p.get("title", "REJECTED."), "InterDisplay-Black.otf", 176, 940, -.035))
    bump = 1 + .05 * (1 - frac)
    fb = F("InterDisplay-Black.otf", f.size * bump)
    text(im, d, (W / 2, 290 - (fb.size - f.size) / 2), p.get("title", "REJECTED."), fb, "grad", 1, -fb.size * .035, center=True)
    cnt = p.get("count_from", 30) + n
    lab = f"{cnt} {p.get('count_label', 'REJECTION EMAILS')}"
    fl = F("Inter-ExtraBold.otf", 40); w = tlen(d, lab, fl, 0) + 70
    d.rounded_rectangle((W / 2 - w / 2, 500, W / 2 + w / 2, 572), 36, fill=PINK + (255,))
    text(im, d, (W / 2, 513), lab, fl, WHITE, 1, 0, center=True)
    # inbox list, newest on top
    x0, x1, top, rh, gap = 90, W - 90, 620, 124, 14
    for j in range(min(n, 7)):
        idx = n - 1 - j; r = rows[idx % len(rows)]
        y = top if j == 0 else top + (j - (1 - frac)) * (rh + gap)
        a = frac if j == 0 else 1
        if y + rh > 1500: a *= clamp((1500 - y) / rh)
        if a <= 0: continue
        sc = .94 + .06 * frac if j == 0 else 1
        cx = W / 2; hw = (x1 - x0) / 2 * sc
        d.rounded_rectangle((cx - hw, y, cx + hw, y + rh), 24, fill=(255, 255, 255, int(255 * a)))
        col = AV[idx % len(AV)]
        d.ellipse((cx - hw + 26, y + 30, cx - hw + 90, y + 94), fill=col + (int(255 * a),))
        text(im, d, (cx - hw + 58, y + 46), r[0][0], F("Inter-ExtraBold.otf", 30), WHITE, a, 0, center=True)
        text(im, d, (cx - hw + 112, y + 24), r[0], F("Inter-ExtraBold.otf", 32), INK, a, 0)
        text(im, d, (cx - hw + 112, y + 70), r[1], F("Inter-Medium.otf", 27), (110, 104, 130), a, 0)
        mono(d, (cx + hw - 110, y + 30), "NOW", 20, PINK, 255 * a, 3)
        d.ellipse((cx + hw - 44, y + 34, cx + hw - 28, y + 50), fill=PINK + (int(255 * a),))

VIS = dict(hook=v_hook, word=v_word, counter=v_counter, rows=v_rows, chat=v_chat, shortlist=v_shortlist,
           strike=v_strike, stack=v_stack, end=v_end, fixnow=v_fixnow, inbox=v_inbox)

# ---------- glitch cut ----------
def glitch(layer, amt, seed):
    if amt <= 0: return layer
    a = np.array(layer); r = np.random.default_rng(seed); out = a.copy(); y = 0
    while y < H:
        h = int(r.integers(12, 90)); dx = int(r.integers(-1, 2) * r.integers(0, 70) * amt)
        out[y:y + h] = np.roll(a[y:y + h], dx, axis=1); y += h
    ghost = np.roll(out, int(18 * amt), axis=1).copy()
    ghost[..., 0] = np.maximum(ghost[..., 0], 200); ghost[..., 3] = (ghost[..., 3] * .45 * amt).astype(np.uint8)
    im = Image.fromarray(ghost); im.alpha_composite(Image.fromarray(out)); return im

def caption(d, words, idx, th):
    if idx < 0: return
    cs = (idx // 4) * 4; chunk = words[cs:cs + 4]
    f = F("Inter-ExtraBold.otf", 42); sp = d.textlength(" ", font=f)
    ws = [d.textlength(w, font=f) for w in chunk]; x = (W - sum(ws) - sp * (len(chunk) - 1)) / 2
    for i, w in enumerate(chunk):
        d.text((x, 1480), w, font=f, fill=(PINK if cs + i == idx else th[2]) + (255,)); x += ws[i] + sp

HOOK_OFFSET = 0.9

def sfx_events(beats):
    ev = []
    for i, bt in enumerate(beats):
        s, v, p = bt["start"], bt["b"]["v"], bt["b"].get("p", {})
        if v == "inbox":
            off = (HOOK_OFFSET + bt["b"].get("hook_extra", 0)) if i == 0 else 0
            ev.append((s, "impact", 1.0))
            k, every = 1, p.get("every", .17)
            while k * every - off < bt["dur"]:
                tt = k * every - off
                if tt >= 0: ev += [(s + tt, "pop", .7, {"freq": 1500}), (s + tt + .05, "pop", .5, {"freq": 2100})]
                k += 1
            continue
        if i > 0: ev.append((s - .1, "whoosh", .6))
        if v == "word": ev.append((s, "impact", .9))
        elif v == "hook":
            for j in range(len(p.get("lines", []))): ev.append((s + j * p.get("stagger", .28), "pop", .5, {"freq": 700 + 120 * j}))
        elif v == "counter":
            for j in range(14): ev.append((s + .1 + j * .09, "tick", .7))
            if p.get("after"): ev.append((s + p.get("after_at", 1.5), "pop", .6, {"freq": 1100}))
        elif v in ("rows", "shortlist"):
            ev.append((s, "impact", .7))
            for j in range(len(p.get("rows", []))): ev.append((s + .4 + j * .2, "pop", .55, {"freq": 800 + 120 * j}))
            if p.get("toast"): ev.append((s + .35 + len(p["rows"]) * .22 + .2, "ding", .7))
        elif v == "chat":
            ev.append((s, "impact", .7))
            for j in range(len(p.get("msgs", []))): ev.append((s + .4 + j * .3, "pop", .6, {"freq": 900 + 150 * j}))
            if p.get("badge"): ev.append((s + .5 + len(p["msgs"]) * .3, "ding", .7))
        elif v == "strike": ev += [(s + .45, "swish", 1.0), (s + .9, "pop", .7, {"freq": 1250})]
        if i + 1 < len(beats) and beats[i + 1]["b"]["v"] == "fixnow":
            tt = .2
            while tt < bt["dur"]: ev.append((s + tt, "clock", .55, {"freq": 1900 if int(tt / .5) % 2 == 0 else 1300})); tt += .5
        if v == "stack":
            stp = p.get("step", min(.45, bt["dur"] * .7 / max(1, len(p.get("lines", [])))))
            for j in range(len(p.get("lines", []))): ev.append((s + j * stp, "impact" if j == 0 else "pop", .55, {} if j == 0 else {"freq": 900 + 100 * j}))
        elif v == "end": ev += [(s - .6, "riser", .8), (s + .05, "impact", .8), (s + .85, "ding", 1.0)]
        elif v == "fixnow":
            pp = dict(p, _ws=[w - s for w in bt["ws"]], _words=bt["words"]); dur = bt["dur"]
            # clock that speeds up for the whole card (hurry-up feel) + heartbeat underneath
            tt, j, iv = 0.0, 0, .45
            while tt < dur - .5:
                ev.append((s + tt, "clock", .9, {"freq": 1900 if j % 2 == 0 else 1300})); j += 1
                iv = max(.13, iv * .93); tt += iv
            hb = .1
            while hb < dur - .9: ev.append((s + hb, "heartbeat", .7)); hb += max(.42, .75 - hb * .06)
            tn, _ = cue(pp, p.get("now_cue", "now"), default=.5); ev.append((s + tn, "impact", 1.0))
            after = -1
            for k2, (cw, _) in enumerate(p.get("checks", [])):
                tc, after = cue(pp, cw, after, default=1.2 + k2 * 1.2); ev += [(s + tc, "pop", .8, {"freq": 1200 + 150 * k2}), (s + tc + .05, "swish", .5)]
            tb = p.get("button_at", max(1.0, dur - 1.6))
            ev += [(s + tb - .7, "riser", 1.0), (s + tb, "impact", .9), (s + tb + .05, "ding", 1.0)]
    return ev

def main(spec_path, out):
    from kokoro_onnx import Kokoro
    spec = json.load(open(spec_path))
    global HOOK_OFFSET; HOOK_OFFSET = spec.get("hook_offset", 0.9)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from music import make_track, duck_mix
    k = Kokoro(os.path.join(TTS_DIR, "kokoro.onnx"), os.path.join(TTS_DIR, "voices.bin"))
    voice, speed = spec.get("voice", "am_michael"), spec.get("speed", 1.08)
    sr, audio, beats, T = 24000, [], [], 0.0
    for b in spec["beats"]:
        s, sr = k.create(b.get("tts", b["vo"]), voice=voice, speed=b.get("speed", speed), lang="en-us")
        nz = np.nonzero(np.abs(s) > 0.01)[0]
        if len(nz): s = s[max(0, nz[0] - 600): nz[-1] + 1200]
        need = max(len(s) / sr + b.get("pad", 0.1), b.get("min", 0))
        seg = np.concatenate([s, np.zeros(int(need * sr) - len(s))]); dur = len(seg) / sr
        words = b["vo"].split(); speech = len(s) / sr
        wts = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 2 for w in words])
        beats.append(dict(b=b, start=T, dur=dur, words=words, ws=[T + speech * wts[i] / wts[-1] for i in range(len(words))]))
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
    n = len(beats)
    for fi in range(int(T * FPS) + 1):
        tg = fi / FPS
        bi = next((i for i, x in enumerate(beats) if x["start"] <= tg < x["start"] + x["dur"]), n - 1); bt = beats[bi]
        th = THEMES[bt["b"].get("bg", "dark")]
        im = bg_image(bt["b"].get("bg", "dark")).copy(); im.alpha_composite(GRAIN[int(tg * 12) % 3])
        tl = tg - bt["start"]
        if bi == 0: tl += spec.get("hook_offset", 0.9) + bt["b"].get("hook_extra", 0)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        pp = dict(bt["b"].get("p", {}), _ws=[w - bt["start"] for w in bt["ws"]], _words=bt["words"])
        VIS[bt["b"]["v"]](layer, ld, tl, bt["dur"], pp, th)
        if bi > 0 and spec.get("glitch", True): layer = glitch(layer, 1 - prog(tg - bt["start"], 0, .16), fi)
        im.alpha_composite(layer)
        cl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(cl)
        chrome(cl, d, th, bi, n, clamp((tg - bt["start"]) / bt["dur"]), spec, bt["b"].get("p", {}).get("sample", False))
        if spec.get("captions", False):
            idx = max([i for i, s in enumerate(bt["ws"]) if tg >= s], default=-1); caption(d, bt["words"], idx, th)
        im.alpha_composite(cl)
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav)
    print(f"{out}: {T:.1f}s, {len(beats)} beats")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
