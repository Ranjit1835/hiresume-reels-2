"""Isometric 'diorama' explainer engine (SWE/AI concepts channel).
Two modes per beat: 'world' (2.5D isometric islands, objects, packets, chips) and 'board' (grid bg, flow chips, code/terminal typing).
Usage: python3 engine_iso.py spec.py out.mp4      (spec is a Python file defining SPEC dict)
"""
import sys, os, math, re, subprocess, runpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import soundfile as sf
from kokoro_onnx import Kokoro

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
TTS = os.path.expanduser("~/tts")
ID = "/usr/share/fonts/opentype/inter/"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
MONO_R = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
_fc = {}
def F(name, size):
    k = (name, int(size))
    if k not in _fc:
        p = {"mono": MONO, "monor": MONO_R}.get(name, ID + name)
        _fc[k] = ImageFont.truetype(p, int(size))
    return _fc[k]

# palette (bright low-poly like reference)
SKY1, SKY2 = (222, 236, 250), (150, 196, 240)
WATER1, WATER2 = (88, 160, 235), (60, 130, 220)
GRASS = (143, 209, 106); BLUE = (47, 111, 224); NAVY = (36, 52, 92); RED = (226, 60, 70)
GREEN_OK = (40, 170, 90); YELLOW = (255, 196, 40); WHITE = (255, 255, 255); INK = (30, 40, 70)
ORANGE = (240, 140, 50); PURPLE = (130, 90, 220); GREY = (150, 160, 180)

def clamp(x, a=0., b=1.): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eback(x):
    x = clamp(x); c1 = 1.5; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def prog(t, s, d): return clamp((t - s) / d)
def shade(c, k): return tuple(int(clamp(v * k, 0, 255)) for v in c)
def lerp(a, b, t): return a + (b - a) * t

# ---------------- camera / projection ----------------
S0 = 62.0
class Cam:
    def __init__(s, tx, ty, tz, zoom): s.t = (tx, ty, tz); s.z = zoom
    def raw(s, x, y, z): return ((x - y) * .866, (x + y) * .5 - z)
    def p(s, x, y, z):
        rx, ry = s.raw(x, y, z); cx, cy = s.raw(*s.t); k = S0 * s.z
        return (W / 2 + (rx - cx) * k, H * .56 + (ry - cy) * k)

def cam_lerp(a, b, t):
    return Cam(*(lerp(a.t[i], b.t[i], t) for i in range(3)), lerp(a.z, b.z, t))

# ---------------- primitives ----------------
def poly(d, pts, fill, outline=None):
    d.polygon([(int(x), int(y)) for x, y in pts], fill=fill, outline=outline)

def box(d, cam, x, y, z, w, dd, h, col, top=None, edge=True):
    P = cam.p
    topf = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + dd, z + h), P(x, y + dd, z + h)]
    right = [P(x + w, y, z), P(x + w, y + dd, z), P(x + w, y + dd, z + h), P(x + w, y, z + h)]
    left = [P(x, y + dd, z), P(x + w, y + dd, z), P(x + w, y + dd, z + h), P(x, y + dd, z + h)]
    oc = shade(col, .45) if edge else None
    poly(d, right, shade(col, .78), oc); poly(d, left, shade(col, .6), oc)
    poly(d, topf, top or shade(col, 1.08), oc)
    return left, right, topf

def face_pt(q, u, v):  # bilinear on quad [p0,p1,p2,p3] (p0-p1 bottom edge, p3-p2 top edge)
    a = (lerp(q[0][0], q[1][0], u), lerp(q[0][1], q[1][1], u))
    b = (lerp(q[3][0], q[2][0], u), lerp(q[3][1], q[2][1], u))
    return (lerp(a[0], b[0], v), lerp(a[1], b[1], v))

def island(d, cam, x, y, w, dd, col=GRASS):
    box(d, cam, x, y, -1.2, w, dd, .9, shade(col, .75), top=None, edge=False)
    box(d, cam, x, y, -.3, w, dd, .3, col, top=col, edge=False)

def laptop(d, cam, x, y, z=0, screen=(30, 39, 64), err=False):
    box(d, cam, x, y, z, 1.8, 1.3, .14, (70, 84, 120))
    lf, rf, tf = box(d, cam, x, y, z + .14, 1.8, .12, 1.25, (60, 72, 104))
    inner = [face_pt(lf, .07, .08), face_pt(lf, .93, .08), face_pt(lf, .93, .92), face_pt(lf, .07, .92)]
    poly(d, inner, (200, 50, 60) if err else screen)
    cols = [(90, 220, 140), (250, 170, 70), (110, 170, 255), (90, 220, 140), (250, 120, 160)]
    for i in range(5):
        v = .82 - i * .15; u1 = .3 + (i * 37 % 50) / 100
        a, b = face_pt(inner, .08, v), face_pt(inner, u1, v)
        d.line([a, b], fill=WHITE if err else cols[i], width=max(2, int(4 * cam.z)))

def rack(d, cam, x, y, z=0, col=NAVY, h=2.6, t=0):
    lf, rf, tf = box(d, cam, x, y, z, 1.2, 1.2, h, col)
    n = int(h / .32)
    for i in range(n):
        v = (i + .6) / n
        for q in (lf, rf):
            d.line([face_pt(q, .1, v), face_pt(q, .9, v)], fill=shade(col, 1.6), width=max(1, int(3 * cam.z)))
        led = face_pt(lf, .85, v + .02); r = 3 * cam.z
        on = (int(t * 6 + i * 3) % 4) != 0
        d.ellipse((led[0] - r, led[1] - r, led[0] + r, led[1] + r), fill=(90, 230, 140) if on else (40, 80, 60))

def pawn(d, cam, x, y, z=0, col=(205, 228, 250)):
    bx, by = cam.p(x, y, z); hx, hy = cam.p(x, y, z + 1.15); k = S0 * cam.z
    d.polygon([(bx - .32 * k, by), (bx + .32 * k, by), (hx + .12 * k, hy + .25 * k), (hx - .12 * k, hy + .25 * k)], fill=col, outline=shade(col, .6))
    d.ellipse((bx - .32 * k, by - .12 * k, bx + .32 * k, by + .12 * k), fill=col, outline=shade(col, .6))
    r = .24 * k; d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=col, outline=shade(col, .6))

def plank(d, cam, x0, y0, x1, y1, wdt=1.2):
    # straight bridge between two points along x or y axis
    if abs(x1 - x0) > abs(y1 - y0):
        box(d, cam, min(x0, x1), y0 - wdt / 2, -.25, abs(x1 - x0), wdt, .18, (196, 150, 105), edge=False)
    else:
        box(d, cam, x0 - wdt / 2, min(y0, y1), -.25, wdt, abs(y1 - y0), .18, (196, 150, 105), edge=False)

def chip(d, xy, text, style="blue", k=1.0, size=34):
    if k <= 0: return
    col = {"blue": BLUE, "red": RED, "green": GREEN_OK, "yellow": (220, 150, 0), "ink": INK}[style]
    f = F("mono", size * (.6 + .4 * k)); tw = d.textlength(text, font=f); th = size * (.6 + .4 * k)
    x, y = xy; pad = 22 * k
    box_ = (x - tw / 2 - pad, y - th / 2 - 14, x + tw / 2 + pad, y + th / 2 + 14)
    d.rounded_rectangle((box_[0] + 4, box_[1] + 6, box_[2] + 4, box_[3] + 6), 16, fill=(20, 40, 80, 70))
    d.rounded_rectangle(box_, 16, fill=WHITE + (int(255 * clamp(k)),), outline=col + (int(255 * clamp(k)),), width=4)
    d.text((x - tw / 2, y - th / 2 - 4), text, font=f, fill=col + (int(255 * clamp(k)),))

def mark(d, xy, ok, k, s=34):
    if k <= 0: return
    x, y = xy; s *= eback(k)
    if ok:
        d.line([(x - s, y), (x - s * .3, y + s * .7), (x + s, y - s * .8)], fill=GREEN_OK, width=int(s * .35), joint="curve")
    else:
        d.line([(x - s * .7, y - s * .7), (x + s * .7, y + s * .7)], fill=RED, width=int(s * .32))
        d.line([(x + s * .7, y - s * .7), (x - s * .7, y + s * .7)], fill=RED, width=int(s * .32))

# ---------------- backgrounds ----------------
def make_world_bg():
    a = np.zeros((H, W, 3), np.float32); hz = int(H * .30)
    for i in range(3):
        a[:hz, :, i] = np.linspace(SKY1[i], SKY2[i], hz)[:, None]
        a[hz:, :, i] = np.linspace(WATER1[i], WATER2[i], H - hz)[:, None]
    return Image.fromarray(a.astype(np.uint8)).convert("RGBA")
WORLD_BG = make_world_bg()
def make_board_bg():
    im = Image.new("RGBA", (W, H), (226, 234, 245, 255)); d = ImageDraw.Draw(im)
    for x in range(0, W, 54): d.line([(x, 0), (x, H)], fill=(208, 220, 236), width=2)
    for y in range(0, H, 54): d.line([(0, y), (W, y)], fill=(208, 220, 236), width=2)
    return im
BOARD_BG = make_board_bg()

def waves(d, T):
    for i in range(14):
        y = H * .33 + (i * 97) % int(H * .65)
        x = ((i * 233) + T * 25 * (1 + i % 3)) % (W + 300) - 150
        d.line([(x, y), (x + 90 + i % 4 * 30, y)], fill=(170, 210, 250, 120), width=4)

# ---------------- header ----------------
def header(d, spec, chapter, cprog):
    d.rectangle((0, 0, W, 235), fill=(255, 255, 255, 150))
    f = F("mono", 26)
    d.text((44, 60), spec["title"].upper(), font=f, fill=INK + (255,))
    tag = spec["tag"].upper(); tw = d.textlength(tag, font=f)
    d.text((W - 44 - tw, 60), tag, font=f, fill=BLUE + (255,))
    ch = spec["chapters"]; n = len(ch); x0, x1, y = 90, W - 90, 150
    d.line([(x0, y), (x1, y)], fill=(200, 210, 228), width=4)
    if chapter >= 0:
        xe = x0 + (x1 - x0) * (chapter + cprog) / max(1, n - 1)
        d.line([(x0, y), (min(x1, xe), y)], fill=BLUE, width=6)
    fl = F("mono", 18)
    for i, c in enumerate(ch):
        x = x0 + (x1 - x0) * i / max(1, n - 1); done = i <= chapter
        r = 14
        d.ellipse((x - r, y - r, x + r, y + r), fill=WHITE, outline=BLUE if done else (190, 200, 220), width=4)
        if done: d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=BLUE)
        lw = d.textlength(c.upper(), font=fl)
        d.text((x - lw / 2, y + 26), c.upper(), font=fl, fill=(BLUE if i == chapter else GREY) + (255,))

# ---------------- board widgets ----------------
def flow(d, items, y, active, t):
    n = len(items); gap = 26; w = (W - 120 - gap * (n - 1)) / n
    for i, (a, b) in enumerate(items):
        k = eo(prog(t, i * .12, .3))
        if k <= 0: continue
        x = 60 + i * (w + gap); on = i == active
        d.rounded_rectangle((x + 4, y + 6, x + w + 4, y + 106), 14, fill=(20, 40, 80, 50))
        d.rounded_rectangle((x, y, x + w, y + 100), 14, fill=(NAVY if on else WHITE) + (255,), outline=BLUE, width=4)
        fa, fb = F("mono", 24), F("mono", 18)
        tw = d.textlength(a, font=fa); d.text((x + w / 2 - tw / 2, y + 18), a, font=fa, fill=(WHITE if on else INK) + (255,))
        tw = d.textlength(b, font=fb); d.text((x + w / 2 - tw / 2, y + 60), b, font=fb, fill=(BLUE if not on else (160, 200, 255)) + (255,))

def window(d, box_, title, lines, t, dark=False, speed=26, hl=None, start=.2):
    x0, y0, x1, y1 = box_
    d.rounded_rectangle((x0 + 6, y0 + 8, x1 + 6, y1 + 8), 16, fill=(20, 40, 80, 60))
    d.rounded_rectangle(box_, 16, fill=((22, 30, 52) if dark else WHITE) + (255,), outline=BLUE, width=4)
    d.rounded_rectangle((x0, y0, x1, y0 + 58), 16, fill=BLUE + (255,)); d.rectangle((x0, y0 + 40, x1, y0 + 58), fill=BLUE + (255,))
    f = F("mono", 24); tw = d.textlength(title, font=f); d.text(((x0 + x1) / 2 - tw / 2, y0 + 14), title, font=f, fill=WHITE + (255,))
    chars = max(0, (t - start) * speed); used = 0; y = y0 + 90; fl = F("mono", 30)
    for i, ln in enumerate(lines):
        if isinstance(ln, tuple): txt, col = ln
        else: txt, col = ln, ((220, 230, 250) if dark else INK)
        show = txt[:int(max(0, chars - used))]; used += len(txt) + 4
        if not show and chars < used - len(txt) - 4: break
        if hl is not None and i == hl and len(show) == len(txt):
            d.rounded_rectangle((x0 + 18, y - 8, x1 - 18, y + 44), 8, outline=GREEN_OK, width=4)
        d.text((x0 + 34, y), show, font=fl, fill=col + (255,)); y += 62
        if y > y1 - 40: break

# ---------------- main render ----------------
def render(spec, out):
    k = Kokoro(os.path.join(TTS, "kokoro.onnx"), os.path.join(TTS, "voices.bin"))
    voice, speed = spec.get("voice", "am_michael"), spec.get("speed", 1.05)
    sr, audio, beats, T = 24000, [], [], 0.0
    for b in spec["beats"]:
        s, sr = k.create(b.get("tts", b["vo"]), voice=voice, speed=speed, lang="en-us")
        nz = np.nonzero(np.abs(s) > .01)[0]
        if len(nz): s = s[max(0, nz[0] - 600): nz[-1] + 1500]
        seg = np.concatenate([s, np.zeros(int(b.get("pad", .25) * sr))]); dur = len(seg) / sr
        words = b["vo"].split(); sp = len(s) / sr
        wts = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 2 for w in words])
        beats.append(dict(b=b, start=T, dur=dur, words=words, ws=[T + sp * wts[i] / wts[-1] for i in range(len(words))]))
        audio.append(seg); T += dur
    audio.append(np.zeros(int(.4 * sr))); beats[-1]["dur"] += .4; T += .4
    vt = np.concatenate(audio)
    from music import make_track, duck_mix
    import sfx
    mus = make_track(len(vt) / sr + .1, sr, bpm=spec.get("bpm", 92), seed=spec.get("music_seed", 5))
    vt = duck_mix(vt, mus, sr, bed=.08, ducked=.028)
    ev = []
    for i, bt in enumerate(beats):
        if i: ev.append((bt["start"] - .1, "whoosh", .6))
        for c in bt["b"].get("chips", []): ev.append((bt["start"] + c.get("at", 0), "pop", .5, {"freq": 1200 if c.get("style") != "red" else 500}))
        for m in bt["b"].get("marks", []): ev.append((bt["start"] + m.get("at", 0), "pop", .6, {"freq": 1400 if m["ok"] else 420}))
        if bt["b"].get("packet"): ev.append((bt["start"] + bt["b"]["packet"].get("at", .2), "swish", .9))
        for w_ in bt["b"].get("windows", []):
            n = sum(len(l if isinstance(l, str) else l[0]) for l in w_["lines"])
            st = bt["start"] + w_.get("start", .2)
            for j in range(0, n, 3): ev.append((st + j / w_.get("speed", 26), "tick", .35))
    vt = vt + sfx.render(ev, len(vt) / sr)[:len(vt)] * .5
    vt = vt / max(1., np.max(np.abs(vt)) / .97)
    wav = out + ".wav"; sf.write(wav, vt.astype(np.float32), sr)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-shortest",
                           "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    world = spec["world"]
    cams = [Cam(*bt["b"].get("cam", (0, 0, 0, 1))) for bt in beats]
    for fi in range(int(T * FPS) + 1):
        tg = fi / FPS
        bi = max(i for i, bt in enumerate(beats) if bt["start"] <= tg or i == 0)
        bt = beats[bi]; b = bt["b"]; t = tg - bt["start"]
        mode = b.get("mode", "world")
        if mode == "world":
            prev = cams[bi - 1] if bi > 0 and beats[bi - 1]["b"].get("mode", "world") == "world" else cams[bi]
            cam = cam_lerp(prev, cams[bi], eio(t / .7))
            cam.z *= 1 + .015 * math.sin(tg * .8)
            im = WORLD_BG.copy(); d = ImageDraw.Draw(im); waves(d, tg)
            world(d, cam, tg, b.get("state", {}))
            pk = b.get("packet")
            if pk:
                pp = eio(prog(t, pk.get("at", .2), pk.get("dur", 1.1)))
                a, c = pk["path"][0], pk["path"][-1]
                x, y = lerp(a[0], c[0], pp), lerp(a[1], c[1], pp); z = lerp(a[2], c[2], pp) + math.sin(math.pi * pp) * pk.get("arc", 3)
                box(d, cam, x - .3, y - .3, z, .6, .6, .45, YELLOW)
                if pk.get("label"):
                    sx, sy = cam.p(x, y, z + 1.6); chip(d, (sx, sy), pk["label"], pk.get("style", "ink"), 1, 28)
            for c in b.get("chips", []):
                kk = eback(prog(t, c.get("at", 0), .35))
                if "world" in c: sx, sy = cam.p(*c["world"])
                else: sx, sy = c["xy"]
                chip(d, (sx, sy), c["text"], c.get("style", "blue"), kk, c.get("size", 34))
            for m in b.get("marks", []):
                sx, sy = cam.p(*m["world"]); mark(d, (sx, sy), m["ok"], prog(t, m.get("at", 0), .3))
        else:
            im = BOARD_BG.copy(); d = ImageDraw.Draw(im)
            if b.get("flow"): flow(d, b["flow"], 290, b.get("flow_active", -1), t)
            if b.get("big"):
                kk = eo(prog(t, 0, .4)); f = F("InterDisplay-Black.otf", b.get("big_size", 110))
                for j, ln in enumerate(b["big"]):
                    tw = d.textlength(ln, font=f)
                    d.text((W / 2 - tw / 2, 620 + j * b.get("big_size", 110) * 1.05 + 30 * (1 - kk)), ln, font=f, fill=(BLUE if j == len(b["big"]) - 1 else INK) + (int(255 * kk),))
            for w_ in b.get("windows", []):
                window(d, w_["box"], w_["title"], w_["lines"], t, w_.get("dark", False), w_.get("speed", 26), w_.get("hl"), w_.get("start", .2))
            for c in b.get("chips", []):
                chip(d, c["xy"], c["text"], c.get("style", "blue"), eback(prog(t, c.get("at", 0), .35)), c.get("size", 34))
        ch = b.get("chapter", -1); header(d, spec, ch, 0)
        # captions
        idx = max([i for i, s_ in enumerate(bt["ws"]) if tg >= s_], default=-1)
        if idx >= 0:
            cs = (idx // 4) * 4; chunk = bt["words"][cs:cs + 4]; f = F("Inter-ExtraBold.otf", 46)
            spw = d.textlength(" ", font=f); ws_ = [d.textlength(w, font=f) for w in chunk]; tot = sum(ws_) + spw * (len(chunk) - 1)
            x = (W - tot) / 2; y = 1600
            d.rounded_rectangle((x - 26, y - 14, x + tot + 26, y + 70), 20, fill=(20, 30, 60, 175))
            for j, w in enumerate(chunk):
                d.text((x, y), w, font=f, fill=(YELLOW if cs + j == idx else WHITE) + (255,)); x += ws_[j] + spw
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav)
    print(f"{out}: {T:.1f}s, {len(beats)} beats")

if __name__ == "__main__":
    spec = runpy.run_path(sys.argv[1])["SPEC"]
    render(spec, sys.argv[2])
