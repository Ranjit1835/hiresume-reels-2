"""'Skit' reel engine: a student asks, an original mascot bot ("Byte") answers, and the dark concept cards
from engine_cards pop up above the bot. Two voices, lip-flap from the audio level, shot cuts, word captions.
Usage: python3 engine_skit.py spec.py out.mp4
"""
import sys, os, math, re, subprocess, runpy
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import engine_cards as EC
from engine_cards import F, A, clamp, eo, esm, eback, prog, lerp, PAINT, CW, CH, ACC, ACC2, AMB, TXT, BG

W, H, FPS = 1080, 1920, 30
SKIN = (176, 120, 88); SKIN_D = (150, 98, 70); HAIR = (28, 22, 24); HOOD = (40, 56, 92); HOOD_D = (30, 42, 72)
SHELL = (232, 236, 242); SHELL_D = (196, 202, 212); SCREEN = (16, 22, 30)

# ---------------- backdrop (screen space, prerendered) ----------------
def backdrop():
    bw, bh = 1500, 2500
    y = np.linspace(0, 1, bh)[:, None]
    top = np.array([14, 18, 34]); mid = np.array([24, 22, 36]); bot = np.array([46, 30, 24])
    g = np.where(y < .55, top + (mid - top) * (y / .55), mid + (bot - mid) * ((y - .55) / .45))
    im = Image.fromarray(np.repeat(g[:, None, :], bw, 1).reshape(bh, bw, 3).astype(np.uint8)).convert("RGBA")
    glow = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(glow)
    rng = np.random.default_rng(3)
    d.rounded_rectangle((820, 380, 1420, 1250), 20, fill=(10, 14, 30, 255), outline=(40, 44, 60, 255), width=10)  # window
    for _ in range(140):  # city lights
        x, yy = rng.uniform(840, 1400), rng.uniform(700, 1230); r = rng.uniform(3, 9)
        c = [(255, 200, 120), (120, 200, 255), (255, 140, 120), (56, 242, 205)][rng.integers(4)]
        d.ellipse((x - r, yy - r, x + r, yy + r), fill=c + (int(rng.uniform(90, 220)),))
    d.line((1120, 380, 1120, 1250), fill=(40, 44, 60, 255), width=10); d.line((820, 815, 1420, 815), fill=(40, 44, 60, 255), width=10)
    for _ in range(40):  # string-light bokeh along the top
        x = rng.uniform(0, bw); yy = 200 + 40 * math.sin(x / 140); r = rng.uniform(5, 9)
        d.ellipse((x - r, yy - r, x + r, yy + r), fill=(255, 220, 160, 230))
    glow = glow.filter(ImageFilter.GaussianBlur(3)); im.alpha_composite(glow)
    lamp = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(lamp)
    d.ellipse((-300, 300, 700, 1300), fill=(255, 170, 90, 70)); lamp = lamp.filter(ImageFilter.GaussianBlur(160)); im.alpha_composite(lamp)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 1560, bw, bh), fill=(58, 36, 26, 255))  # desk
    for i in range(14): d.line((0, 1600 + i * 64, bw, 1590 + i * 66), fill=(66, 42, 30, 255), width=4)
    d.rectangle((0, 1556, bw, 1572), fill=(84, 56, 40, 255))
    return im

# ---------------- characters (drawn into 2x sprites) ----------------
def student(t, mouth, talking, eyebrow=0.0, S=2):
    w, h = 520 * S, 760 * S; im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def E(box, **k): d.ellipse([v * S for v in box], **k)
    def R(box, r, **k): d.rounded_rectangle([v * S for v in box], r * S, **k)
    bob = (6 * math.sin(t * 2.2) + (3 * math.sin(t * 9) if talking else 0)); tilt = 0
    R((70, 470, 450, 900), 150, fill=HOOD)                                      # hoodie body
    R((150, 430, 370, 520), 60, fill=HOOD_D)                                    # hood collar
    d.line([(220 * S, 500 * S), (210 * S, 610 * S)], fill=ACC, width=8 * S); d.line([(300 * S, 500 * S), (310 * S, 610 * S)], fill=ACC, width=8 * S)
    E((204, 600, 218, 618), fill=ACC); E((302, 600, 316, 618), fill=ACC)
    R((222, 390 + bob, 298, 480), 30, fill=SKIN_D)                              # neck
    y0 = bob
    E((88, 190 + y0, 142, 300 + y0), fill=SKIN_D); E((378, 190 + y0, 432, 300 + y0), fill=SKIN_D)   # ears
    E((110, 60 + y0, 410, 440 + y0), fill=SKIN)                                 # face
    E((100, 20 + y0, 420, 210 + y0), fill=HAIR)                                 # hair
    for cx, cy, r in ((120, 150, 50), (400, 150, 50), (180, 40, 60), (260, 20, 64), (340, 40, 60), (110, 100, 46), (410, 100, 46)):
        E((cx - r, cy - r + y0, cx + r, cy + r + y0), fill=HAIR)
    blink = (t % 3.7) > 3.55
    for ex in (200, 320):
        ey = 255 + y0
        if blink: d.line([((ex - 30) * S, ey * S), ((ex + 30) * S, ey * S)], fill=HAIR, width=7 * S)
        else:
            E((ex - 30, ey - 26, ex + 30, ey + 26), fill=(250, 250, 250)); E((ex - 15, ey - 16, ex + 13, ey + 16), fill=(40, 26, 20))
            E((ex - 7, ey - 10, ex + 1, ey - 2), fill=(255, 255, 255))
        by = ey - 52 - 16 * eyebrow
        d.line([((ex - 34) * S, (by + 6) * S), ((ex + 30) * S, (by - 2) * S)], fill=HAIR, width=10 * S)
    for ex in (200, 320): R((ex - 48, 216 + y0, ex + 48, 296 + y0), 22, outline=(24, 24, 28), width=7)   # glasses
    d.line([(248 * S, (250 + y0) * S), (272 * S, (250 + y0) * S)], fill=(24, 24, 28), width=6 * S)
    d.line([(260 * S, (290 + y0) * S), (250 * S, (330 + y0) * S), (266 * S, (334 + y0) * S)], fill=SKIN_D, width=6 * S)    # nose
    mo = clamp(mouth); my = 372 + y0
    if mo > .08: E((228, my - 8, 292, my + 8 + 44 * mo), fill=(90, 30, 36)); E((240, my + 18 * mo + 4, 280, my + 8 + 40 * mo), fill=(200, 90, 100))
    else: d.arc([224 * S, (my - 24) * S, 296 * S, (my + 14) * S], 20, 160, fill=(90, 30, 36), width=7 * S)
    return im.resize((w // S, h // S), Image.LANCZOS)

def bot(t, mouth, talking, amp_hist, S=2):
    """'Byte': a round monitor-head robot with a dark screen face; mouth = live waveform bars."""
    w, h = 460 * S, 560 * S; im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def E(box, **k): d.ellipse([v * S for v in box], **k)
    def R(box, r, **k): d.rounded_rectangle([v * S for v in box], r * S, **k)
    hop = abs(math.sin(t * 3.0)) * (10 if talking else 4); y0 = -hop
    E((110, 520, 350, 552), fill=(0, 0, 0, 90))                                  # shadow
    R((150, 380 + y0, 310, 500 + y0), 50, fill=SHELL_D)                          # body
    R((196, 410 + y0, 264, 450 + y0), 14, fill=ACC)                              # chest light
    R((160, 490 + y0, 210, 525 + y0), 14, fill=SHELL_D); R((250, 490 + y0, 300, 525 + y0), 14, fill=SHELL_D)   # feet
    wave = math.sin(t * 8) * (18 if talking else 4)
    d.line([(150 * S, (420 + y0) * S), (95 * S, (450 + y0 + wave) * S)], fill=SHELL_D, width=22 * S)
    d.line([(310 * S, (420 + y0) * S), (365 * S, (450 + y0 - wave) * S)], fill=SHELL_D, width=22 * S)
    E((80, 436 + y0 + wave, 112, 468 + y0 + wave), fill=SHELL); E((348, 436 + y0 - wave, 380, 468 + y0 - wave), fill=SHELL)
    d.line([(230 * S, (90 + y0) * S), (230 * S, (40 + y0) * S)], fill=SHELL_D, width=10 * S)  # antenna
    on = (t % 1.2) < .6; E((214, 20 + y0, 246, 52 + y0), fill=ACC if on else (60, 120, 110))
    R((50, 90 + y0, 410, 390 + y0), 90, fill=SHELL)                              # head
    R((84, 124 + y0, 376, 356 + y0), 64, fill=SCREEN)                            # screen
    blink = (t % 4.1) > 3.95
    for ex in (176, 284):
        if blink: R((ex - 30, 210 + y0, ex + 30, 222 + y0), 6, fill=ACC)
        else: R((ex - 24, 176 + y0, ex + 24, 250 + y0), 22, fill=ACC)
    n = 9                                                                          # waveform mouth
    for i in range(n):
        a = amp_hist[i] if talking else 0; bh_ = 6 + 46 * a
        x = 230 + (i - (n - 1) / 2) * 16
        R((x - 5, 300 - bh_ / 2 + y0, x + 5, 300 + bh_ / 2 + y0), 5, fill=ACC)
    E((104, 268 + y0, 136, 286 + y0), fill=(255, 120, 150, 120)); E((324, 268 + y0, 356, 286 + y0), fill=(255, 120, 150, 120))  # cheeks
    return im.resize((w // S, h // S), Image.LANCZOS)

def heart(d, x, y, s, a):
    c = A(ACC2, a); d.ellipse((x - s, y - s * .6, x, y + s * .4), fill=c); d.ellipse((x, y - s * .6, x + s, y + s * .4), fill=c)
    d.polygon([(x - s * .95, y), (x + s * .95, y), (x, y + s * 1.05)], fill=c)

# ---------------- render ----------------
WORLD = {"student": (330, 1150), "bot": (800, 1330)}     # character anchor points in world space (desk top y = 1556)
SHOTS = {"wide": (545, 1270, 1.22), "student": (330, 1060, 1.55), "bot": (800, 1180, 1.25)}

def render(spec, out):
    kk = Kokoro(os.path.join(EC.TTS, "kokoro.onnx"), os.path.join(EC.TTS, "voices.bin"))
    voices = spec["voices"]; sr = 24000; audio, beats, T = [], [], 0.0
    for b in spec["beats"]:
        s, sr = kk.create(b.get("tts", b["vo"]), voice=voices[b["who"]], speed=spec.get("speed", 1.08), lang="en-us")
        nz = np.nonzero(np.abs(s) > .01)[0]
        if len(nz): s = s[max(0, nz[0] - 500): nz[-1] + 1500]
        seg = np.concatenate([s, np.zeros(int(b.get("pad", .2) * sr))]); dur = len(seg) / sr
        words = b["vo"].split(); sp = len(s) / sr; wts = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 2 for w in words])
        beats.append(dict(b=b, start=T, dur=dur, words=words, ws=[T + sp * wts[i] / wts[-1] for i in range(len(words))]))
        audio.append(seg); T += dur
    audio.append(np.zeros(int(.6 * sr))); beats[-1]["dur"] += .6; T += .6
    vt = np.concatenate(audio)
    hop = sr // FPS; nfr = len(vt) // hop + 2
    rms = np.array([np.sqrt(np.mean(vt[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(vt) else 0 for i in range(nfr)])
    rms = np.clip(rms / (np.percentile(rms[rms > 0], 95) + 1e-9), 0, 1)
    from music import make_track, duck_mix
    import sfx
    vt = duck_mix(vt, make_track(len(vt) / sr + .1, sr, bpm=spec.get("bpm", 104), seed=spec.get("music_seed", 7)), sr, bed=.075, ducked=.025)
    ev = []
    card_start = {}
    for i, bt in enumerate(beats):
        b = bt["b"]
        if i and b["shot"] != beats[i - 1]["b"]["shot"]: ev.append((bt["start"] - .05, "swish", .5))
        if b.get("card") and b["card"] not in card_start:
            card_start[b["card"]] = bt["start"]; ev.append((bt["start"] + .05, "pop", .6, {"freq": 700}))
    if spec.get("hearts_from") is not None: ev.append((beats[spec["hearts_from"]]["start"], "ding", .5))
    fx = sfx.render(ev, len(vt) / sr)[:len(vt)]; fx = np.pad(fx, (0, len(vt) - len(fx))); vt = vt + fx * .45
    vt = vt / max(1., np.max(np.abs(vt)) / .97)
    wav = out + ".wav"; sf.write(wav, vt.astype(np.float32), sr)
    cards = {c["id"]: c for c in spec["cards"]}
    for cid_, c in cards.items():  # resolve "<x>_beat" -> seconds relative to this card's first beat
        starts = [bt["start"] - card_start.get(cid_, 0) for bt in beats if bt["b"].get("card") == cid_]
        for key in [k for k in c["p"] if k.endswith("_beat")]:
            n = c["p"][key]; c["p"][key[:-5] + "_at"] = (starts[n] if n < len(starts) else 99) + .3
        if "seq" in c["p"]: c["p"]["_keys"] = [((starts[b] if b < len(starts) else 99) + o, nd) for b, o, nd in c["p"]["seq"]]
    bg = backdrop()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                           "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    rng = np.random.default_rng(5); hearts = [(rng.uniform(60, W - 60), rng.uniform(0, 2.5), rng.uniform(26, 58), rng.uniform(-40, 40)) for _ in range(46)]
    for fi in range(int(T * FPS) + 1):
        tg = fi / FPS
        bi = max([i for i, bt in enumerate(beats) if bt["start"] <= tg], default=0); bt = beats[bi]; b = bt["b"]
        # shot: hard cut at beat change, slow push-in within the shot run
        run0 = bi
        while run0 > 0 and beats[run0 - 1]["b"]["shot"] == b["shot"]: run0 -= 1
        ts = tg - beats[run0]["start"]
        sx_, sy_, sz = SHOTS[b["shot"]]; z = sz * (1 + .012 * ts) * (1 + .05 * (1 - eo(ts / .35)))
        cx0, cy0 = W / 2, H * .5
        def S(x, y): return (cx0 + (x - sx_) * z, cy0 + (y - sy_) * z)
        # background with parallax
        px, py = (sx_ - 560) * .25, (sy_ - 1150) * .25; bz = 1 + (z - 1) * .25
        crop = bg.crop((int(210 + px), int(290 + py), int(210 + px + W / bz), int(290 + py + H / bz))).resize((W, H), Image.BILINEAR)
        im = crop.copy(); d = ImageDraw.Draw(im, "RGBA")
        # desk edge in world space
        dy = S(0, 1556)[1]; d.rectangle((0, dy, W, H), fill=(58, 36, 26, 255)); d.rectangle((0, dy, W, dy + 14 * z), fill=(84, 56, 40, 255))
        for i in range(10): yy = dy + (40 + i * 70) * z; d.line((0, yy, W, yy - 8), fill=(66, 42, 30, 255), width=3)
        a_now = rms[min(fi, len(rms) - 1)]; hist = [rms[max(0, min(len(rms) - 1, fi - k))] * (.6 + .4 * math.sin(k * 1.7 + tg * 20) ** 2) for k in range(9)]
        talk_s, talk_b = b["who"] == "student", b["who"] == "bot"
        # student (behind desk) and bot (on desk)
        sp = student(tg, a_now * 1.3 if talk_s else 0, talk_s, b.get("brow", 0) if talk_s else 0)
        sw, sh = int(sp.width * z * 1.25), int(sp.height * z * 1.25); x, y = S(*WORLD["student"])
        im.alpha_composite(sp.resize((sw, sh), Image.BICUBIC), (int(x - sw / 2), int(y - sh * .42)))
        d = ImageDraw.Draw(im, "RGBA"); dy = S(0, 1556)[1]
        d.rectangle((0, dy, W, H), fill=(58, 36, 26, 255)); d.rectangle((0, dy, W, dy + 14 * z), fill=(84, 56, 40, 255))
        for i in range(10): yy = dy + (40 + i * 70) * z; d.line((0, yy, W, yy - 8), fill=(66, 42, 30, 255), width=3)
        bp = bot(tg, a_now, talk_b, hist); bw_, bh_ = int(bp.width * z), int(bp.height * z); x, y = S(*WORLD["bot"])
        im.alpha_composite(bp.resize((bw_, bh_), Image.BICUBIC), (int(x - bw_ / 2), int(y - bh_ * .5)))
        # card above the bot (screen space), pops in on its first beat, stays while the shot is "bot"
        if b.get("card"):
            c = cards[b["card"]]; lt = tg - card_start[b["card"]]
            k = eback(prog(lt, 0, .35)); sc = 1.12 * (.6 + .4 * k)
            ci = PAINT[c["type"]](c["p"], lt); cw, ch = int(CW * sc), int(CH * sc)
            ci = ci.resize((cw, ch), Image.BICUBIC); ci.putalpha(Image.eval(ci.getchannel("A"), lambda v, kk_=clamp(k): int(v * kk_)))
            im.alpha_composite(ci, (int(W / 2 - cw / 2), int(250 + (1 - k) * 60)))
        d = ImageDraw.Draw(im, "RGBA")
        # hearts burst
        if spec.get("hearts_from") is not None and tg >= beats[spec["hearts_from"]]["start"]:
            th = tg - beats[spec["hearts_from"]]["start"]
            for hx, delay, hs, drift in hearts:
                u = th - delay
                if u < 0: continue
                hy = H * .95 - u * 520; heart(d, hx + drift * math.sin(u * 3), hy, hs, clamp(1.4 - u * .5))
        # header
        hd = F("mono", 26); d.text((48, 70), spec["title"], font=hd, fill=A(TXT, 1))
        d.text((W - 48 - d.textlength(spec["tag"], font=hd), 70), spec["tag"], font=hd, fill=A(ACC, 1))
        # captions: bold white with black stroke, current word on accent box; speaker chip above
        idx = max([i for i, s_ in enumerate(bt["ws"]) if tg >= s_], default=-1)
        if idx >= 0:
            f = F("Inter-ExtraBold.otf", 54); spw = d.textlength(" ", font=f)
            if "groups" not in bt:
                gs, cur_, wsum = [], [], 0
                for wi, wd in enumerate(bt["words"]):
                    ww = d.textlength(wd, font=f)
                    if cur_ and (wsum + spw + ww > W - 140 or len(cur_) >= 4): gs.append(cur_); cur_, wsum = [], 0
                    cur_.append(wi); wsum += (spw if len(cur_) > 1 else 0) + ww
                if cur_: gs.append(cur_)
                bt["groups"] = gs
            g = next(g for g in bt["groups"] if idx in g); chunk = [bt["words"][i] for i in g]; ws_ = [d.textlength(wd, font=f) for wd in chunk]
            tot = sum(ws_) + spw * (len(chunk) - 1); x = (W - tot) / 2; y = H * .80
            name = spec["names"][b["who"]]; fn = F("mono", 26); nw = d.textlength(name, font=fn)
            d.rounded_rectangle((W / 2 - nw / 2 - 16, y - 58, W / 2 + nw / 2 + 16, y - 18), 20, fill=A(ACC if talk_b else (255, 255, 255), 1))
            d.text((W / 2 - nw / 2, y - 52), name, font=fn, fill=A(BG, 1))
            for j, wd in enumerate(chunk):
                gi = g[0] + j
                if gi == idx: d.rounded_rectangle((x - 8, y - 2, x + ws_[j] + 8, y + 66), 10, fill=A(ACC, 1)); col = BG
                else: col = TXT
                d.text((x, y), wd, font=f, fill=A(col, 1), stroke_width=0 if gi == idx else 5, stroke_fill=A((0, 0, 0), 1)); x += ws_[j] + spw
        ff.stdin.write(im.convert("RGBA").tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav); print(f"{out}: {T:.1f}s")

if __name__ == "__main__":
    sys.modules["engine_skit"] = sys.modules[__name__]
    render(runpy.run_path(sys.argv[1])["SPEC"], sys.argv[2])
