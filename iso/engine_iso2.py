"""Isometric explainer engine v2 — own visual identity ("light tech diorama"), smooth motion, portrait or landscape.
All screen positions in specs are NORMALIZED (0..1). Usage: python3 engine_iso2.py spec.py out.mp4
"""
import sys, os, math, re, subprocess, runpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
TTS = os.path.expanduser("~/tts")
ID = "/usr/share/fonts/opentype/inter/"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
FPS = 30
G = {"W": 1080, "H": 1920}            # set per render
def W(): return G["W"]
def H(): return G["H"]
def U(): return min(G["W"], G["H"]) / 1080.0   # ui scale

_fc = {}
def F(name, size):
    k = (name, int(size))
    if k not in _fc: _fc[k] = ImageFont.truetype(MONO if name == "mono" else ID + name, max(8, int(size)))
    return _fc[k]

# ---- identity palette ----
BG1, BG2 = (246, 244, 255), (214, 226, 255)
TILE_TOP, TILE_S1, TILE_S2 = (252, 252, 255), (196, 204, 238), (164, 174, 220)
INDIGO = (88, 86, 230); CORAL = (255, 104, 92); MINT = (24, 190, 150); AMBER = (255, 176, 46)
SKY = (66, 160, 255); SLATE = (52, 58, 96); INK = (34, 36, 70); MUTE = (140, 146, 180); WHITE = (255, 255, 255)
PLUM = (170, 90, 230)

def clamp(x, a=0., b=1.): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return x * x * (3 - 2 * x) if x < 1 else 1.0
def esm(x): x = clamp(x); return x ** 3 * (x * (6 * x - 15) + 10)
def eback(x):
    x = clamp(x); c1 = 1.3; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def prog(t, s, d): return clamp((t - s) / d)
def shade(c, k): return tuple(int(clamp(v * k, 0, 255)) for v in c)
def lerp(a, b, t): return a + (b - a) * t
def mix(c1, c2, t): return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))

# ---- camera ----
S0 = 62.0
class Cam:
    def __init__(s, tx, ty, tz, zoom, ox=0.0): s.t = (tx, ty, tz); s.z = zoom; s.ox = ox
    def raw(s, x, y, z): return ((x - y) * .866, (x + y) * .5 - z)
    def p(s, x, y, z):
        rx, ry = s.raw(x, y, z); cx, cy = s.raw(*s.t); k = S0 * s.z * U()
        return (W() / 2 + (rx - cx) * k + s.ox, H() * G.get("cy", .56) + (ry - cy) * k)
    def k(s): return S0 * s.z * U()
def cam_lerp(a, b, t): return Cam(*(lerp(a.t[i], b.t[i], t) for i in range(3)), lerp(a.z, b.z, t))

# ---- primitives ----
def poly(d, pts, fill, outline=None, width=1):
    d.polygon([(int(x), int(y)) for x, y in pts], fill=fill, outline=outline)

def box(d, cam, x, y, z, w, dd, h, col, top=None, edge=None):
    P = cam.p
    topf = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + dd, z + h), P(x, y + dd, z + h)]
    right = [P(x + w, y, z), P(x + w, y + dd, z), P(x + w, y + dd, z + h), P(x + w, y, z + h)]
    left = [P(x, y + dd, z), P(x + w, y + dd, z), P(x + w, y + dd, z + h), P(x, y + dd, z + h)]
    poly(d, right, shade(col, .82), edge); poly(d, left, shade(col, .66), edge)
    poly(d, topf, top or shade(col, 1.1), edge)
    return left, right, topf

def face_pt(q, u, v):
    a = (lerp(q[0][0], q[1][0], u), lerp(q[0][1], q[1][1], u)); b = (lerp(q[3][0], q[2][0], u), lerp(q[3][1], q[2][1], u))
    return (lerp(a[0], b[0], v), lerp(a[1], b[1], v))

def shadow(d, cam, x, y, rx, ry_, a=60):
    sx, sy = cam.p(x, y, 0); k = cam.k()
    d.ellipse((sx - rx * k, sy - ry_ * k, sx + rx * k, sy + ry_ * k), fill=(60, 60, 120, a))

def platform(d, cam, x, y, w, dd, accent=INDIGO):
    box(d, cam, x, y, -.9, w, dd, .9, TILE_S1, top=TILE_TOP)
    # accent rim on the two front edges
    P = cam.p; lw = max(2, int(5 * cam.z * U()))
    d.line([P(x + w, y, 0), P(x + w, y + dd, 0), P(x, y + dd, 0)], fill=accent, width=lw)
    # subtle grid on top
    for i in range(1, int(w)):
        d.line([P(x + i, y, 0), P(x + i, y + dd, 0)], fill=(232, 234, 250), width=1)
    for j in range(1, int(dd)):
        d.line([P(x, y + j, 0), P(x + w, y + j, 0)], fill=(232, 234, 250), width=1)

def laptop(d, cam, x, y, z=0, T=0, err=False):
    shadow(d, cam, x + .9, y + .7, 1.2, .55, 45)
    box(d, cam, x, y, z, 1.8, 1.3, .12, (210, 214, 236))
    lf, rf, tf = box(d, cam, x, y, z + .12, 1.8, .1, 1.2, (190, 196, 226))
    inner = [face_pt(lf, .07, .09), face_pt(lf, .93, .09), face_pt(lf, .93, .91), face_pt(lf, .07, .91)]
    poly(d, inner, (230, 70, 80) if err else (28, 30, 58))
    cols = [MINT, AMBER, SKY, PLUM, MINT]
    for i in range(5):
        v = .8 - i * .15; u1 = .3 + ((i * 37 + int(T * 2) * 13) % 50) / 100
        d.line([face_pt(inner, .08, v), face_pt(inner, u1, v)], fill=WHITE if err else cols[i], width=max(2, int(4 * cam.z * U())))

def rack(d, cam, x, y, z=0, col=INDIGO, h=2.6, T=0):
    shadow(d, cam, x + .6, y + .6, 1.0, .5, 45)
    lf, rf, tf = box(d, cam, x, y, z, 1.2, 1.2, h, col)
    n = max(3, int(h / .34))
    for i in range(n):
        v = (i + .55) / n
        for q in (lf, rf): d.line([face_pt(q, .12, v), face_pt(q, .88, v)], fill=shade(col, 1.35), width=max(1, int(3 * cam.z * U())))
        led = face_pt(lf, .84, v + .03); r = 3.2 * cam.z * U(); on = (int(T * 5 + i * 7) % 5) != 0
        d.ellipse((led[0] - r, led[1] - r, led[0] + r, led[1] + r), fill=(120, 255, 190) if on else shade(col, .5))

def pawn(d, cam, x, y, T=0, col=(255, 255, 255)):
    bob = .05 * math.sin(T * 2.4)
    shadow(d, cam, x, y, .45, .2, 50)
    bx, by = cam.p(x, y, bob); hx, hy = cam.p(x, y, 1.15 + bob); k = cam.k(); oc = shade(INDIGO, .9)
    d.polygon([(bx - .3 * k, by), (bx + .3 * k, by), (hx + .1 * k, hy + .24 * k), (hx - .1 * k, hy + .24 * k)], fill=col, outline=oc)
    d.ellipse((bx - .3 * k, by - .11 * k, bx + .3 * k, by + .11 * k), fill=col, outline=oc)
    r = .23 * k; d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=col, outline=oc)

def cable(d, cam, a, b, T=0, col=INDIGO):
    """dashed animated link between two ground points (data line)"""
    n = 26
    for i in range(n):
        if (i + int(T * 8)) % 3 == 0: continue
        t0, t1 = i / n, (i + .6) / n
        p0 = cam.p(lerp(a[0], b[0], t0), lerp(a[1], b[1], t0), .05); p1 = cam.p(lerp(a[0], b[0], t1), lerp(a[1], b[1], t1), .05)
        d.line([p0, p1], fill=col + (170,), width=max(2, int(5 * cam.z * U())))

def orb(d, xy, r, col, glow=True):
    x, y = xy
    if glow:
        for g in range(4, 0, -1):
            rr = r * (1 + g * .35); d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=col + (int(28 / g),))
    d.ellipse((x - r, y - r, x + r, y + r), fill=col + (255,))
    d.ellipse((x - r * .45, y - r * .6, x - r * .05, y - r * .2), fill=(255, 255, 255, 170))

STYLE = {"indigo": INDIGO, "coral": CORAL, "mint": MINT, "amber": (230, 140, 0), "ink": SLATE, "sky": SKY}
def chip(d, xy, text, style="indigo", k=1.0, size=34, a=1.0):
    if k <= 0: return
    col = STYLE[style]; s = size * U() * (.92 + .08 * k); f = F("Inter-Bold.otf", s)
    tw = d.textlength(text, font=f); x, y = xy; y += (1 - k) * 22 * U(); al = int(255 * clamp(k) * a)
    padx, pady = 26 * U(), 16 * U(); dot = s * .36
    x0, x1 = x - tw / 2 - padx - dot * 1.4, x + tw / 2 + padx; y0, y1 = y - s / 2 - pady, y + s / 2 + pady
    d.rounded_rectangle((x0, y0 + 7 * U(), x1, y1 + 7 * U()), int((y1 - y0) / 2), fill=(40, 40, 110, int(50 * clamp(k) * a)))
    d.rounded_rectangle((x0, y0, x1, y1), int((y1 - y0) / 2), fill=col + (al,))
    cx = x0 + padx * .8 + dot / 2; d.ellipse((cx - dot / 2, y - dot / 2, cx + dot / 2, y + dot / 2), fill=(255, 255, 255, int(al * .85)))
    d.text((x - tw / 2 + dot * .7, y - s * .62), text, font=f, fill=(255, 255, 255, al))

def mark(d, xy, ok, k, s=34):
    if k <= 0: return
    x, y = xy; s *= eback(k) * U(); col = MINT if ok else CORAL; r = s * 1.25
    d.ellipse((x - r, y - r, x + r, y + r), fill=col + (255,))
    if ok: d.line([(x - s * .55, y), (x - s * .12, y + s * .45), (x + s * .6, y - s * .45)], fill=WHITE, width=int(s * .3), joint="curve")
    else:
        d.line([(x - s * .45, y - s * .45), (x + s * .45, y + s * .45)], fill=WHITE, width=int(s * .3))
        d.line([(x + s * .45, y - s * .45), (x - s * .45, y + s * .45)], fill=WHITE, width=int(s * .3))

# ---- backgrounds ----
def make_bg(dots=False):
    w, h = W(), H(); a = np.zeros((h, w, 3), np.float32)
    for i in range(3): a[..., i] = np.linspace(BG1[i], BG2[i], h)[:, None]
    im = Image.fromarray(a.astype(np.uint8)).convert("RGBA"); d = ImageDraw.Draw(im)
    step = int(48 * U())
    if dots:
        for x in range(0, w, step):
            for y in range(0, h, step): d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(190, 198, 236))
    else:  # faint isometric floor lines
        for c in range(-h, w + h, step * 2):
            d.line([(c, 0), (c + h * 1.732, h)], fill=(226, 230, 252), width=2)
            d.line([(c, 0), (c - h * 1.732, h)], fill=(226, 230, 252), width=2)
    return im

# ---- header ----
def header(d, spec, chapter, cp):
    u = U(); hh = 200 * u if H() > W() else 150 * u
    d.rectangle((0, 0, W(), hh), fill=(255, 255, 255, 185))
    f = F("Inter-ExtraBold.otf", 30 * u); d.text((44 * u, 34 * u), spec["title"], font=f, fill=INK + (255,))
    tag = spec["tag"].upper(); ft = F("Inter-Bold.otf", 22 * u); tw = d.textlength(tag, font=ft)
    d.rounded_rectangle((W() - 44 * u - tw - 36 * u, 30 * u, W() - 44 * u, 74 * u), int(22 * u), fill=INDIGO + (255,))
    d.text((W() - 44 * u - tw - 18 * u, 38 * u), tag, font=ft, fill=WHITE + (255,))
    ch = spec["chapters"]; n = len(ch); gap = 12 * u; x0 = 44 * u; tot = W() - 88 * u; sw = (tot - gap * (n - 1)) / n
    y = hh - 74 * u if H() > W() else hh - 60 * u
    fl = F("Inter-Bold.otf", 20 * u)
    for i, c in enumerate(ch):
        x = x0 + i * (sw + gap)
        done = i < chapter; cur = i == chapter
        d.rounded_rectangle((x, y, x + sw, y + 10 * u), int(5 * u), fill=(224, 228, 248, 255))
        fillw = sw if done else (sw * cp if cur else 0)
        if fillw > 0: d.rounded_rectangle((x, y, x + max(10 * u, fillw), y + 10 * u), int(5 * u), fill=INDIGO + (255,))
        lw = d.textlength(c, font=fl)
        d.text((x + sw / 2 - lw / 2, y + 20 * u), c, font=fl, fill=(INDIGO if cur else (MUTE if not done else SLATE)) + (255,))

# ---- board widgets (normalized boxes) ----
def NB(b): return (b[0] * W(), b[1] * H(), b[2] * W(), b[3] * H())
def flow(d, items, y, active, t):
    u = U(); n = len(items); gap = 20 * u; m = 50 * u; w = (W() - 2 * m - gap * (n - 1)) / n; y = y * H(); hb = 100 * u
    for i, (a, b) in enumerate(items):
        k = eo(prog(t, i * .1, .35))
        if k <= 0: continue
        x = m + i * (w + gap); on = i == active; yy = y + (1 - k) * 20 * u
        d.rounded_rectangle((x, yy + 6 * u, x + w, yy + hb + 6 * u), int(18 * u), fill=(40, 40, 110, int(40 * k)))
        d.rounded_rectangle((x, yy, x + w, yy + hb), int(18 * u), fill=(INDIGO if on else WHITE) + (int(255 * k),))
        fa, fb = F("Inter-ExtraBold.otf", 24 * u), F("Inter-Medium.otf", 19 * u)
        tw = d.textlength(a, font=fa); d.text((x + w / 2 - tw / 2, yy + 20 * u), a, font=fa, fill=(WHITE if on else INK) + (int(255 * k),))
        tw = d.textlength(b, font=fb); d.text((x + w / 2 - tw / 2, yy + 58 * u), b, font=fb, fill=((210, 210, 255) if on else MUTE) + (int(255 * k),))
        if i < n - 1:
            ax = x + w + gap * .15; d.polygon([(ax, yy + hb / 2 - 7 * u), (ax + gap * .7, yy + hb / 2), (ax, yy + hb / 2 + 7 * u)], fill=INDIGO + (int(200 * k),))

def window(d, box_, title, lines, t, dark=False, speed=26, hl=None, start=.2, fs=30):
    u = U(); x0, y0, x1, y1 = NB(box_); k = eo(prog(t, 0, .4)); y0 += (1 - k) * 30 * u; y1 += (1 - k) * 30 * u
    d.rounded_rectangle((x0, y0 + 10 * u, x1, y1 + 10 * u), int(22 * u), fill=(40, 40, 110, int(50 * k)))
    d.rounded_rectangle((x0, y0, x1, y1), int(22 * u), fill=((24, 26, 52) if dark else WHITE) + (int(255 * k),))
    for i, c in enumerate((CORAL, AMBER, MINT)):
        cx = x0 + (30 + i * 28) * u; d.ellipse((cx - 8 * u, y0 + 22 * u, cx + 8 * u, y0 + 38 * u), fill=c + (int(255 * k),))
    f = F("Inter-Bold.otf", 22 * u); tw = d.textlength(title, font=f)
    d.text(((x0 + x1) / 2 - tw / 2, y0 + 18 * u), title, font=f, fill=(MUTE if dark else INK) + (int(255 * k),))
    chars = max(0, (t - start) * speed); used = 0; y = y0 + 80 * u; fl = F("mono", fs * u)
    for i, ln in enumerate(lines):
        txt, col = (ln if isinstance(ln, tuple) else (ln, (225, 230, 250) if dark else INK))
        n = int(max(0, chars - used)); show = txt[:n]; used += len(txt) + 5
        if n <= 0 and txt: break
        if hl is not None and i == hl and len(show) == len(txt):
            d.rounded_rectangle((x0 + 18 * u, y - 8 * u, x1 - 18 * u, y + fs * u * 1.5), int(10 * u), fill=(88, 86, 230, 60))
        d.text((x0 + 32 * u, y), show, font=fl, fill=col + (255,))
        if 0 < n < len(txt) and int(t * 3) % 2 == 0:
            cx = x0 + 32 * u + d.textlength(show, font=fl); d.rectangle((cx + 2, y, cx + 14 * u, y + fs * u * 1.1), fill=MINT)
        y += fs * u * 1.9
        if y > y1 - 30 * u: break

def cards(d, items, top, t, cols=1):
    """list of (title, desc, style) rows that slide in"""
    u = U(); m = 70 * u; gap = 22 * u; ncol = cols; cw = (W() - 2 * m - gap * (ncol - 1)) / ncol; ch = 120 * u
    for i, (ti, de, st) in enumerate(items):
        k = eo(prog(t, .2 + i * .45, .4))
        if k <= 0: continue
        r, c = divmod(i, ncol); x = m + c * (cw + gap) + (1 - k) * 40 * u; y = top * H() + r * (ch + gap)
        d.rounded_rectangle((x, y + 8 * u, x + cw, y + ch + 8 * u), int(22 * u), fill=(40, 40, 110, int(40 * k)))
        d.rounded_rectangle((x, y, x + cw, y + ch), int(22 * u), fill=(255, 255, 255, int(255 * k)))
        col = STYLE[st]; ft = F("Inter-ExtraBold.otf", 40 * u); tw = d.textlength(ti, font=ft); bw = max(150 * u, tw + 56 * u)
        d.rounded_rectangle((x, y, x + bw, y + ch), int(22 * u), fill=col + (int(255 * k),))
        d.rectangle((x + bw - 30 * u, y, x + bw, y + ch), fill=col + (int(255 * k),))
        d.text((x + bw / 2 - tw / 2, y + ch / 2 - 26 * u), ti, font=ft, fill=(255, 255, 255, int(255 * k)))
        fd = F("Inter-SemiBold.otf", 32 * u); d.text((x + bw + 30 * u, y + ch / 2 - 22 * u), de, font=fd, fill=INK + (int(255 * k),))

def bigtext(d, lines, y, size, t, accent_last=True):
    u = U(); f = F("InterDisplay-Black.otf", size * u)
    for j, ln in enumerate(lines):
        k = eo(prog(t, j * .12, .45)); tw = d.textlength(ln, font=f)
        col = INDIGO if (accent_last and j == len(lines) - 1) else INK
        d.text((W() / 2 - tw / 2, y * H() + j * size * u * 1.06 + (1 - k) * 30 * u), ln, font=f, fill=col + (int(255 * k),))

# ---- render ----
def render(spec, out):
    landscape = spec.get("aspect") == "landscape"
    G["W"], G["H"] = (1920, 1080) if landscape else (1080, 1920); G["cy"] = .64 if landscape else .56
    WORLD_BG, BOARD_BG = make_bg(False), make_bg(True)
    kk = Kokoro(os.path.join(TTS, "kokoro.onnx"), os.path.join(TTS, "voices.bin"))
    voice, speed = spec.get("voice", "af_heart"), spec.get("speed", 1.0)
    sr, audio, beats, T = 24000, [], [], 0.0
    for b in spec["beats"]:
        s, sr = kk.create(b.get("tts", b["vo"]), voice=voice, speed=b.get("speed", speed), lang="en-us")
        nz = np.nonzero(np.abs(s) > .01)[0]
        if len(nz): s = s[max(0, nz[0] - 600): nz[-1] + 1800]
        seg = np.concatenate([s, np.zeros(int(b.get("pad", .35) * sr))]); dur = max(len(seg) / sr, b.get("min", 0))
        seg = np.concatenate([seg, np.zeros(max(0, int(dur * sr) - len(seg)))])
        words = b["vo"].split(); sp = len(s) / sr
        wts = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 2 for w in words])
        beats.append(dict(b=b, start=T, dur=dur, words=words, ws=[T + sp * wts[i] / wts[-1] for i in range(len(words))]))
        audio.append(seg); T += dur
    audio.append(np.zeros(int(.6 * sr))); beats[-1]["dur"] += .6; T += .6
    vt = np.concatenate(audio)
    from music import make_track, duck_mix
    import sfx
    mus = make_track(len(vt) / sr + .1, sr, bpm=spec.get("bpm", 88), seed=spec.get("music_seed", 5))
    vt = duck_mix(vt, mus, sr, bed=spec.get("music_bed", .075), ducked=spec.get("music_ducked", .025))
    ev = []
    for i, bt in enumerate(beats):
        b = bt["b"]
        if i: ev.append((bt["start"] - .15, "whoosh", .45))
        for c in b.get("chips", []): ev.append((bt["start"] + c.get("at", 0), "pop", .4, {"freq": 1250 if c.get("style") not in ("coral",) else 520}))
        for m in b.get("marks", []): ev.append((bt["start"] + m.get("at", 0), "pop", .55, {"freq": 1450 if m["ok"] else 430}))
        for pk in b.get("packets", []): ev.append((bt["start"] + pk.get("at", .2), "swish", .7))
        for w_ in b.get("windows", []):
            n = sum(len(l if isinstance(l, str) else l[0]) for l in w_["lines"]); st = bt["start"] + w_.get("start", .2)
            for j in range(0, n, 3): ev.append((st + j / w_.get("speed", 26), "tick", .3))
    vt = vt + sfx.render(ev, len(vt) / sr)[:len(vt)] * .45
    vt = vt / max(1., np.max(np.abs(vt)) / .97)
    wav = out + ".wav"; sf.write(wav, vt.astype(np.float32), sr)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W()}x{H()}", "-r", str(FPS),
                           "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-shortest",
                           "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    world = spec["world"]; cams = [Cam(*bt["b"].get("cam", (0, 0, 0, 1))) for bt in beats]
    last_frame, last_bi, XF, xf_from = None, 0, .35, None
    for fi in range(int(T * FPS) + 1):
        tg = fi / FPS
        bi = max([i for i, bt in enumerate(beats) if bt["start"] <= tg], default=0)
        if bi != last_bi: xf_from = last_frame; last_bi = bi
        bt = beats[bi]; b = bt["b"]; t = tg - bt["start"]; mode = b.get("mode", "world")
        if mode == "world":
            pb = bi - 1
            while pb >= 0 and beats[pb]["b"].get("mode", "world") != "world": pb -= 1
            prev = cams[pb] if pb >= 0 else cams[bi]
            cam = cam_lerp(prev, cams[bi], esm(t / b.get("move", 1.2)))
            cam.z *= 1 + .02 * math.sin(tg * .45); cam.ox = 12 * U() * math.sin(tg * .3)
            im = WORLD_BG.copy(); d = ImageDraw.Draw(im, "RGBA")
            world(d, cam, tg, b.get("state", {}))
            for pk in b.get("packets", []):
                p0 = pk.get("at", .2); pd = pk.get("dur", 1.2); pp = esm(prog(t, p0, pd))
                if prog(t, p0, pd) <= 0 or (pk.get("hide_after", False) and prog(t, p0, pd) >= 1): continue
                a, c = pk["path"]; arc = pk.get("arc", 3)
                def at(q): return (lerp(a[0], c[0], q), lerp(a[1], c[1], q), lerp(a[2], c[2], q) + math.sin(math.pi * q) * arc)
                pts = [cam.p(*at(q)) for q in np.linspace(0, pp, 24)]
                if len(pts) > 1: d.line(pts, fill=STYLE[pk.get("style", "coral")] + (110,), width=max(2, int(4 * U())))
                x, y, z = at(pp); shadow(d, cam, x, y, .4, .18, 40)
                orb(d, cam.p(x, y, z), 18 * U() * (1 + .08 * math.sin(tg * 8)), STYLE[pk.get("style", "coral")])
                if pk.get("label"):
                    sx, sy = cam.p(x, y, z + 1.4); chip(d, (sx, sy), pk["label"], pk.get("style", "coral"), 1, 28)
            for c in b.get("chips", []):
                k = eo(prog(t, c.get("at", 0), .45))
                sx, sy = cam.p(*c["world"]) if "world" in c else (c["xy"][0] * W(), c["xy"][1] * H())
                chip(d, (sx, sy), c["text"], c.get("style", "indigo"), k, c.get("size", 34))
            for m in b.get("marks", []):
                mark(d, cam.p(*m["world"]), m["ok"], prog(t, m.get("at", 0), .35))
        else:
            im = BOARD_BG.copy(); d = ImageDraw.Draw(im, "RGBA")
            if b.get("flow"): flow(d, b["flow"], b.get("flow_y", .15 if not landscape else .2), b.get("flow_active", -1), t)
            if b.get("big"): bigtext(d, b["big"], b.get("big_y", .36), b.get("big_size", 110), t, b.get("accent_last", True))
            if b.get("cards"): cards(d, b["cards"], b.get("cards_y", .3), t, b.get("cards_cols", 1))
            for w_ in b.get("windows", []):
                window(d, w_["box"], w_["title"], w_["lines"], t, w_.get("dark", False), w_.get("speed", 26), w_.get("hl"), w_.get("start", .2), w_.get("fs", 30))
            for c in b.get("chips", []):
                chip(d, (c["xy"][0] * W(), c["xy"][1] * H()), c["text"], c.get("style", "indigo"), eo(prog(t, c.get("at", 0), .45)), c.get("size", 34))
        header(d, spec, b.get("chapter", -1), clamp(t / bt["dur"]))
        if spec.get("captions", True):
            idx = max([i for i, s_ in enumerate(bt["ws"]) if tg >= s_], default=-1)
            if idx >= 0:
                u = U(); n_ = spec.get("cap_words", 4); cs = (idx // n_) * n_; chunk = bt["words"][cs:cs + n_]
                f = F("Inter-ExtraBold.otf", spec.get("cap_size", 46) * u); spw = d.textlength(" ", font=f)
                ws_ = [d.textlength(w, font=f) for w in chunk]; tot = sum(ws_) + spw * (len(chunk) - 1)
                x = (W() - tot) / 2; y = H() * spec.get("cap_y", .83)
                d.rounded_rectangle((x - 28 * u, y - 14 * u, x + tot + 28 * u, y + spec.get("cap_size", 46) * u * 1.5), int(24 * u), fill=(34, 36, 80, 200))
                for j, w in enumerate(chunk):
                    d.text((x, y), w, font=f, fill=((255, 196, 120) if cs + j == idx else WHITE) + (255,)); x += ws_[j] + spw
        # smooth crossfade from previous beat's last frame
        if bi > 0 and t < XF and xf_from is not None:
            im = Image.blend(xf_from, im, esm(t / XF))
        last_frame = im
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav)
    print(f"{out}: {T:.1f}s, {len(beats)} beats")

if __name__ == "__main__":
    sys.modules["engine_iso2"] = sys.modules[__name__]  # specs share this module's state (canvas size)
    spec = runpy.run_path(sys.argv[1])["SPEC"]
    render(spec, sys.argv[2])
