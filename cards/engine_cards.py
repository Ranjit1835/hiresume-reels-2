"""'Canvas of cards' kinetic reel engine (AI Engineer series). Dark dot-grid canvas, aqua accent, camera pans card to card,
word-by-word kinetic captions. Usage: python3 engine_cards.py spec.py out.mp4
"""
import sys, os, math, re, subprocess, runpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
TTS = os.path.expanduser("~/tts"); ID = "/usr/share/fonts/opentype/inter/"; MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
W, H, FPS = 1080, 1920, 30
_fc = {}
def F(n, s):
    k = (n, int(s))
    if k not in _fc: _fc[k] = ImageFont.truetype(MONO if n == "mono" else ID + n, max(8, int(s)))
    return _fc[k]

BG = (9, 10, 13); DOT = (34, 38, 46); CARD = (18, 20, 25); EDGE = (44, 48, 58); TXT = (238, 240, 244); DIM = (110, 116, 128)
ACC = (56, 242, 205); ACC2 = (255, 92, 120); AMB = (255, 196, 70); BLU = (110, 150, 255)
TOK = [(56, 242, 205), (255, 140, 90), (150, 120, 255), (255, 210, 80), (90, 180, 255), (255, 100, 160)]

def clamp(x, a=0., b=1.): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def esm(x): x = clamp(x); return x ** 3 * (x * (6 * x - 15) + 10)
def eback(x):
    x = clamp(x); c1 = 1.4; c3 = c1 + 1; return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def prog(t, s, d): return clamp((t - s) / d)
def lerp(a, b, t): return a + (b - a) * t
def A(c, a): return c + (int(clamp(a) * 255),)

CW, CH = 820, 560   # card native size

# ---------------- card painters (draw on card-local RGBA image) ----------------
def card_base(kind_label, title, t):
    im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle((0, 0, CW - 1, CH - 1), 36, fill=A(CARD, 1), outline=A(EDGE, 1), width=3)
    d.text((44, 38), kind_label, font=F("mono", 24), fill=A(ACC, 1))
    d.text((44, 76), title, font=F("Inter-ExtraBold.otf", 52), fill=A(TXT, 1))
    return im, d

def p_hero(p, t):
    im, d = card_base(p.get("label", ""), "", t)
    f = F("InterDisplay-Black.otf", p.get("size", 104))
    for i, ln in enumerate(p["lines"]):
        k = eo(prog(t, .1 + i * .15, .35)); col = ACC if i == len(p["lines"]) - 1 else TXT
        d.text((44, 120 + i * p.get("size", 104) * 1.02 + (1 - k) * 24), ln, font=f, fill=A(col, k))
    return im

def p_tokens(p, t):
    im, d = card_base(p["label"], p["title"], t)
    fs = F("Inter-Bold.otf", 50); x, y = 44, 180
    d.text((44, 160), f'"{p["text"]}"', font=F("Inter-Medium.otf", 40), fill=A(DIM, eo(prog(t, 0, .3))))
    y = 240
    for i, tok in enumerate(p["tokens"]):
        k = eback(prog(t, p.get("at", .6) + i * .22, .3))
        if k <= 0: continue
        shown = tok.replace(" ", "·"); tw = d.textlength(shown, font=fs); w = tw + 36
        if x + w > CW - 44: x, y = 44, y + 140
        col = TOK[i % len(TOK)]
        d.rounded_rectangle((x, y + (1 - k) * 14, x + w, y + 84 + (1 - k) * 14), 18, fill=A(tuple(int(c * .22) for c in col), 1), outline=A(col, clamp(k)), width=3)
        d.text((x + 18, y + 10 + (1 - k) * 14), shown, font=fs, fill=A(col, clamp(k)))
        if p.get("ids") and t > p.get("ids_at", 99):
            ki = eo(prog(t, p["ids_at"] + i * .12, .3)); idt = str(p["ids"][i]); iw = d.textlength(idt, font=F("mono", 30))
            d.text((x + w / 2 - iw / 2, y + 100), idt, font=F("mono", 30), fill=A(TXT, ki))
        x += w + 14
    if p.get("foot") and t > p.get("foot_at", 99):
        d.text((44, CH - 70), p["foot"], font=F("mono", 24), fill=A(DIM, eo(prog(t, p["foot_at"], .4))))
    return im

def p_stat(p, t):
    im, d = card_base(p["label"], p["title"], t)
    for i, (big, small) in enumerate(p["rows"]):
        k = eo(prog(t, .3 + i * .5, .4)); y = 180 + i * 120
        d.text((44 + (1 - k) * 30, y), big, font=F("InterDisplay-Black.otf", 84), fill=A(ACC if i == 0 else TXT, k))
        bw = d.textlength(big, font=F("InterDisplay-Black.otf", 84))
        d.text((64 + bw + (1 - k) * 30, y + 32), small, font=F("Inter-SemiBold.otf", 38), fill=A(DIM, k))
    return im

def p_cost(p, t):
    im, d = card_base(p["label"], p["title"], t)
    for i, (lab, frac, col) in enumerate(p["bars"]):
        y = 200 + i * 120; k = esm(prog(t, .4 + i * .5, 1.0))
        d.text((44, y), lab, font=F("mono", 26), fill=A(TXT, 1))
        d.rounded_rectangle((44, y + 44, CW - 44, y + 84), 20, fill=A((30, 33, 40), 1))
        d.rounded_rectangle((44, y + 44, 44 + max(40, (CW - 88) * frac * k), y + 84), 20, fill=A(col, 1))
    m = eback(prog(t, 1.6, .35))
    if m > 0:
        d.text((44, CH - 80), p["foot"], font=F("Inter-Bold.otf", 34), fill=A(AMB, clamp(m)))
    return im

def p_window(p, t):
    im, d = card_base(p["label"], p["title"], t)
    x0, x1, y = 44, CW - 44, 230; k = esm(prog(t, .3, 2.2)); fill = 1.25 * k
    d.rounded_rectangle((x0, y, x1, y + 90), 22, outline=A(TXT, 1), width=4)
    inner = min(fill, 1.0); d.rounded_rectangle((x0 + 8, y + 8, x0 + 8 + (x1 - x0 - 16) * inner, y + 82), 16, fill=A(ACC, 1))
    if fill > 1.0:
        ov = (fill - 1.0) / .25; d.rounded_rectangle((x1 + 6, y + 8, x1 + 6 + 120 * ov, y + 82), 16, fill=A(ACC2, 1))
        d.text((x0, y + 120), p["overflow"], font=F("Inter-Bold.otf", 34), fill=A(ACC2, eo(ov)))
    d.text((x0, y - 50), p["cap"], font=F("mono", 24), fill=A(DIM, 1))
    return im

def p_compare(p, t):
    im, d = card_base(p["label"], p["title"], t)
    mx = max(n for _, _, n in p["rows"])
    for i, (lang, sent, n) in enumerate(p["rows"]):
        y = 175 + i * 160; k = esm(prog(t, .3 + i * .9, 1.0)); col = ACC if i == 0 else ACC2
        d.text((44, y), lang, font=F("mono", 26), fill=A(DIM, 1))
        fsent = ImageFont.truetype(os.path.expanduser("~/fonts/NotoSansTelugu.ttf"), 34, layout_engine=ImageFont.Layout.RAQM) if any(ord(ch) > 0x0BFF for ch in sent) else F("Inter-SemiBold.otf", 32)
        d.text((44, y + 30), sent, font=fsent, fill=A(TXT, 1))
        bw = (CW - 260) * n / mx * k
        d.rounded_rectangle((44, y + 88, 44 + max(20, bw), y + 124), 18, fill=A(col, 1))
        d.text((60 + bw, y + 86), f"{int(round(n * k))} tokens", font=F("Inter-ExtraBold.otf", 34), fill=A(col, 1))
    if t > p.get("foot_at", 99): d.text((44, CH - 64), p["foot"], font=F("mono", 22), fill=A(DIM, eo(prog(t, p["foot_at"], .4))))
    return im

def p_term(p, t):
    im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle((0, 0, CW - 1, CH - 1), 36, fill=A((12, 13, 17), 1), outline=A(EDGE, 1), width=3)
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))): d.ellipse((36 + i * 34, 34, 56 + i * 34, 54), fill=A(c, 1))
    d.text((CW / 2 - 60, 30), p.get("label", "python3"), font=F("mono", 22), fill=A(DIM, 1))
    chars = max(0, (t - p.get("start", .3)) * p.get("speed", 30)); used = 0; y = 92; f = F("mono", 27)
    for ln in p["lines"]:
        txt, col = ln if isinstance(ln, tuple) else (ln, TXT); n = int(max(0, chars - used)); used += len(txt) + 6
        if n <= 0 and txt: break
        d.text((36, y), txt[:n], font=f, fill=A(col, 1))
        if 0 < n < len(txt) and int(t * 3) % 2 == 0:
            cx = 36 + d.textlength(txt[:n], font=f); d.rectangle((cx + 2, y + 2, cx + 16, y + 32), fill=A(ACC, 1))
        y += 50
    return im

def p_question(p, t):
    im, d = card_base("INTERVIEW QUESTION", "", t)
    f = F("InterDisplay-Black.otf", 62)
    for i, ln in enumerate(p["q"]):
        k = eo(prog(t, .1 + i * .12, .35)); d.text((44, 110 + i * 70 + (1 - k) * 18), ln, font=f, fill=A(TXT, k))
    if t > p.get("a_at", 99):
        k = eback(prog(t, p["a_at"], .35)); y = 120 + len(p["q"]) * 70 + 30
        d.rounded_rectangle((44, y, CW - 44, y + 130), 24, fill=A((14, 60, 52), 1), outline=A(ACC, clamp(k)), width=3)
        for j, ln in enumerate(p["a"]):
            d.text((70, y + 22 + j * 46), ln, font=F("Inter-Bold.otf", 36), fill=A(ACC, clamp(k)))
    return im

def p_cta(p, t):
    im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle((0, 0, CW - 1, CH - 1), 36, fill=A(BG, 1))
    d.text((CW / 2 - d.textlength(p["kicker"], font=F("mono", 26)) / 2, 40), p["kicker"], font=F("mono", 26), fill=A(DIM, 1))
    f = F("InterDisplay-Black.otf", 120); k = eback(prog(t, .1, .4)); tw = d.textlength(p["big"], font=f)
    d.text((CW / 2 - tw / 2, 110 + (1 - k) * 20), p["big"], font=f, fill=A(ACC, clamp(k)))
    k2 = eo(prog(t, .7, .4))
    if k2 > 0:
        d.rounded_rectangle((90, 320, CW - 90, 420), 50, fill=A(CARD, k2), outline=A(EDGE, k2), width=3)
        d.text((134, 345), p["pill"], font=F("Inter-Bold.otf", 40), fill=A(TXT, k2))
        cx = CW - 150; d.ellipse((cx - 30, 340, cx + 30, 400), fill=A(ACC, k2))
        d.polygon([(cx - 10, 380), (cx, 356), (cx + 10, 380)], fill=A(BG, k2)); d.line([(cx, 360), (cx, 388)], fill=A(BG, k2), width=5)
    return im

def p_list(p, t):
    im, d = card_base(p["label"], p["title"], t)
    for i, (k_, v_) in enumerate(p["rows"]):
        k = eo(prog(t, p.get("at", .4) + i * p.get("gap", .6), .35)); y = 175 + i * 118
        if k <= 0: continue
        col = TOK[i % len(TOK)]; fk = F("mono", 28); kw = d.textlength(k_, font=fk) + 40
        d.rounded_rectangle((44 + (1 - k) * 30, y, 44 + kw + (1 - k) * 30, y + 64), 14, fill=A(tuple(int(c * .22) for c in col), k), outline=A(col, k), width=3)
        d.text((64 + (1 - k) * 30, y + 14), k_, font=fk, fill=A(col, k))
        d.text((70 + kw + (1 - k) * 30, y + 8), v_, font=F("Inter-SemiBold.otf", 40), fill=A(TXT, k))
    return im

def p_hops(p, t):
    """vertical chain of nodes; a dot travels node to node by keyframes p['_keys'] = [(time, node), ...]"""
    im, d = card_base(p["label"], p["title"], t)
    nodes = p["nodes"]; n = len(nodes); y0, y1 = 175, CH - 60; xs = 90
    ys = [y0 + (y1 - y0) * i / (n - 1) for i in range(n)]
    keys = p.get("_keys", [(0, 0)]); pos = keys[0][1]; visited = {keys[0][1]}
    for (ta, na), (tb, nb) in zip(keys, keys[1:]):
        if t >= tb: pos = nb; visited.add(nb)
        elif t > ta: pos = lerp(na, nb, esm((t - ta) / min(.9, tb - ta))); break
    done = t >= keys[-1][0] and p.get("done_green", True)
    d.line([(xs, ys[0]), (xs, ys[-1])], fill=A(EDGE, 1), width=6)
    for i, (nm, sub) in enumerate(nodes):
        on = i in visited or abs(pos - i) < .5; col = ACC if on else DIM
        d.ellipse((xs - 20, ys[i] - 20, xs + 20, ys[i] + 20), fill=A(CARD, 1), outline=A(col, 1), width=5)
        if on: d.ellipse((xs - 9, ys[i] - 9, xs + 9, ys[i] + 9), fill=A(col, 1))
        d.text((xs + 50, ys[i] - 30), nm, font=F("Inter-ExtraBold.otf", 38), fill=A(TXT if on else DIM, 1))
        if sub: d.text((xs + 52 + d.textlength(nm, font=F("Inter-ExtraBold.otf", 38)) + 16, ys[i] - 16), sub, font=F("mono", 22), fill=A(DIM, 1))
    py = lerp(ys[int(math.floor(pos))], ys[min(n - 1, int(math.floor(pos)) + 1)], pos - math.floor(pos))
    pc = ACC if done else AMB
    for g in range(3, 0, -1): d.ellipse((xs - 16 - g * 7, py - 16 - g * 7, xs + 16 + g * 7, py + 16 + g * 7), fill=A(pc, .12))
    d.ellipse((xs - 16, py - 16, xs + 16, py + 16), fill=A(pc, 1))
    if p.get("badge") and t > p.get("badge_at", 99):
        k = eback(prog(t, p["badge_at"], .35)); bw = d.textlength(p["badge"], font=F("Inter-Bold.otf", 32)) + 40
        d.rounded_rectangle((CW - 44 - bw, 40, CW - 44, 96), 28, fill=A(ACC, clamp(k)))
        d.text((CW - 24 - bw, 48), p["badge"], font=F("Inter-Bold.otf", 32), fill=A(BG, clamp(k)))
    return im

PAINT = dict(list=p_list, hops=p_hops,hero=p_hero, tokens=p_tokens, stat=p_stat, cost=p_cost, window=p_window, compare=p_compare, term=p_term, question=p_question, cta=p_cta)

# ---------------- render ----------------
def render(spec, out):
    kk = Kokoro(os.path.join(TTS, "kokoro.onnx"), os.path.join(TTS, "voices.bin"))
    voice, speed = spec.get("voice", "af_heart"), spec.get("speed", 1.08)
    sr, audio, beats, T = 24000, [], [], 0.0
    for b in spec["beats"]:
        s, sr = kk.create(b.get("tts", b["vo"]), voice=voice, speed=speed, lang="en-us")
        nz = np.nonzero(np.abs(s) > .01)[0]
        if len(nz): s = s[max(0, nz[0] - 500): nz[-1] + 1500]
        seg = np.concatenate([s, np.zeros(int(b.get("pad", .25) * sr))]); dur = len(seg) / sr
        words = b["vo"].split(); sp = len(s) / sr; wts = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 2 for w in words])
        beats.append(dict(b=b, start=T, dur=dur, words=words, ws=[T + sp * wts[i] / wts[-1] for i in range(len(words))]))
        audio.append(seg); T += dur
    audio.append(np.zeros(int(.5 * sr))); beats[-1]["dur"] += .5; T += .5
    vt = np.concatenate(audio)
    from music import make_track, duck_mix
    import sfx
    vt = duck_mix(vt, make_track(len(vt) / sr + .1, sr, bpm=spec.get("bpm", 104), seed=spec.get("music_seed", 7)), sr, bed=.075, ducked=.025)
    ev = []
    cards = spec["cards"]; cid = {c["id"]: c for c in cards}
    for i, bt in enumerate(beats):
        b = bt["b"]
        if i and b["card"] != beats[i - 1]["b"]["card"]: ev.append((bt["start"] - .2, "whoosh", .6))
        c = cid[b["card"]]
        if b.get("first", True) and c["type"] == "tokens":
            for j in range(len(c["p"]["tokens"])): ev.append((bt["start"] + c["p"].get("at", .6) + j * .22, "pop", .5, {"freq": 900 + 120 * j}))
        if c["type"] == "term" and b.get("first", True):
            n = sum(len(l if isinstance(l, str) else l[0]) for l in c["p"]["lines"])
            for j in range(0, n, 3): ev.append((bt["start"] + c["p"].get("start", .3) + j / c["p"].get("speed", 30), "tick", .3))
        if c["type"] in ("hero", "cta") and b.get("first", True): ev.append((bt["start"] + .1, "impact", .5))
    fx = sfx.render(ev, len(vt) / sr)[:len(vt)]; fx = np.pad(fx, (0, len(vt) - len(fx)))  # sfx can be 1 sample short (rounding)
    vt = vt + fx * .45; vt = vt / max(1., np.max(np.abs(vt)) / .97)
    wav = out + ".wav"; sf.write(wav, vt.astype(np.float32), sr)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                           "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    # card activation time = first beat that shows it
    act = {}
    for bt in beats: act.setdefault(bt["b"]["card"], bt["start"])
    for c in cards:  # resolve "<key>_beat": n  ->  "<key>_at": seconds after card activation
        starts = [bt["start"] - act.get(c["id"], 0) for bt in beats if bt["b"]["card"] == c["id"]]
        for key in [k for k in c["p"] if k.endswith("_beat")]:
            n = c["p"][key]; c["p"][key[:-5] + "_at"] = (starts[n] if n < len(starts) else 99) + .3
        if "seq" in c["p"]:  # [(beat_on_this_card, offset_s, node_index), ...]
            c["p"]["_keys"] = [((starts[b] if b < len(starts) else 99) + o, nd) for b, o, nd in c["p"]["seq"]]
    dotlayer = None
    for fi in range(int(T * FPS) + 1):
        tg = fi / FPS
        bi = max([i for i, bt in enumerate(beats) if bt["start"] <= tg], default=0); bt = beats[bi]; t = tg - bt["start"]
        cur = cid[bt["b"]["card"]]; prevc = cid[beats[bi - 1]["b"]["card"]] if bi else cur
        m = esm(t / .8) if prevc is not cur else 1.0
        camx = lerp(prevc["x"], cur["x"], m); camy = lerp(prevc["y"], cur["y"], m)
        zoom = cur.get("zoom", 1.0) * (1 - .06 * math.sin(math.pi * m) if prevc is not cur else 1) * (1 + .012 * math.sin(tg * .7))
        im = Image.new("RGBA", (W, H), A(BG, 1)); d = ImageDraw.Draw(im, "RGBA")
        cx0, cy0 = W / 2, H * .44
        def S(x, y): return (cx0 + (x - camx) * zoom, cy0 + (y - camy) * zoom)
        step = 46 * zoom; ox = (-camx * zoom) % step; oy = (-camy * zoom) % step
        for gx in np.arange(ox, W, step):
            for gy in np.arange(oy, H, step): d.rectangle((gx, gy, gx + 2, gy + 2), fill=A(DOT, 1))
        # connectors
        for a, b_ in zip(cards, cards[1:]):
            if a["id"] in act and act[a["id"]] <= tg and b_["id"] in act and act[b_["id"]] <= tg + .8:
                d.line([S(a["x"], a["y"]), S(b_["x"], b_["y"])], fill=A(ACC, .35), width=max(2, int(3 * zoom)))
        # visible cards
        for c in cards:
            if c["id"] not in act or act[c["id"]] > tg + .5: continue
            sx, sy = S(c["x"], c["y"]); sw, sh = CW * zoom, CH * zoom
            if sx + sw / 2 < -50 or sx - sw / 2 > W + 50 or sy + sh / 2 < -50 or sy - sh / 2 > H + 50: continue
            lt = tg - act[c["id"]]
            if c is not cur:
                last = [bb for bb in beats if bb["b"]["card"] == c["id"]]
                lt = min(lt, (last[-1]["start"] + last[-1]["dur"] - act[c["id"]]) if last and last[-1]["start"] <= tg else lt)
            ci = PAINT[c["type"]](c["p"], lt)
            if c is not cur: ci.putalpha(Image.eval(ci.getchannel("A"), lambda v: int(v * .45)))
            ci = ci.resize((int(sw), int(sh)), Image.BICUBIC)
            if "counter" in c:
                lab = c["counter"]; f = F("mono", 30 * zoom); fl = F("mono", 20 * zoom)
                d.text((sx - d.textlength("CONCEPT", font=fl) / 2, sy - sh / 2 - 92 * zoom), "CONCEPT", font=fl, fill=A(DIM, 1))
                d.text((sx - d.textlength(lab, font=f) / 2, sy - sh / 2 - 66 * zoom), lab, font=f, fill=A(ACC, 1))
            im.alpha_composite(ci, (int(sx - sw / 2), int(sy - sh / 2)))
        # header
        hd = F("mono", 26); d.text((48, 70), spec["title"], font=hd, fill=A(TXT, 1))
        tg_ = spec["tag"]; d.text((W - 48 - d.textlength(tg_, font=hd), 70), tg_, font=hd, fill=A(ACC, 1))
        # kinetic captions: phrase of up to 5 words, past=white, current=accent box, future=dim
        idx = max([i for i, s_ in enumerate(bt["ws"]) if tg >= s_], default=-1)
        if idx >= 0:
            f = F("Inter-ExtraBold.otf", 50); spw = d.textlength(" ", font=f)
            if "groups" not in bt:  # greedy word groups that fit the screen width (max 5 words)
                gs, cur_, wsum = [], [], 0
                for wi, w in enumerate(bt["words"]):
                    ww = d.textlength(w.upper(), font=f)
                    if cur_ and (wsum + spw + ww > W - 110 or len(cur_) >= 5): gs.append(cur_); cur_, wsum = [], 0
                    cur_.append(wi); wsum += (spw if len(cur_) > 1 else 0) + ww
                if cur_: gs.append(cur_)
                bt["groups"] = gs
            g = next(g for g in bt["groups"] if idx in g); cs = g[0]
            chunk = [bt["words"][i].upper() for i in g]; ws_ = [d.textlength(w, font=f) for w in chunk]
            tot = sum(ws_) + spw * (len(chunk) - 1); x = (W - tot) / 2; y = H * .76
            for j, w in enumerate(chunk):
                gi = cs + j
                if gi == idx:
                    d.rounded_rectangle((x - 8, y - 4, x + ws_[j] + 8, y + 62), 8, fill=A(ACC, 1)); col = BG
                else: col = TXT if gi < idx else (70, 74, 84)
                d.text((x, y), w, font=f, fill=A(col, 1)); x += ws_[j] + spw
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav); print(f"{out}: {T:.1f}s")

if __name__ == "__main__":
    sys.modules["engine_cards"] = sys.modules[__name__]
    render(runpy.run_path(sys.argv[1])["SPEC"], sys.argv[2])
