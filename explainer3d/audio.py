"""Voice + music + sfx for a 3D explainer. Usage: python3 audio.py project_dir
Writes project_dir/audio.wav and project_dir/timeline.json (beat starts, durations, word timings)."""
import sys, os, json, re
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from music import make_track, duck_mix
import sfx

proj = sys.argv[1]; S = json.load(open(os.path.join(proj, "script.json")))
kk = Kokoro(os.path.expanduser("~/tts/kokoro.onnx"), os.path.expanduser("~/tts/voices.bin"))
sr, T, audio, beats = 24000, 0.0, [], []
for b in S["beats"]:
    s, sr = kk.create(b.get("tts", b["vo"]), voice=S.get("voice", "af_heart"), speed=S.get("speed", 1.05), lang="en-us")
    nz = np.nonzero(np.abs(s) > .01)[0]
    if len(nz): s = s[max(0, nz[0] - 500): nz[-1] + 1500]
    seg = np.concatenate([s, np.zeros(int(b.get("pad", .25) * sr))]); dur = len(seg) / sr; sp = len(s) / sr
    words = b["vo"].split(); wts = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 2 for w in words])
    beats.append(dict(id=b["id"], start=T, dur=dur, words=words, ws=[T + sp * wts[i] / wts[-1] for i in range(len(words))]))
    audio.append(seg); T += dur
audio.append(np.zeros(int(.6 * sr))); beats[-1]["dur"] += .6; T += .6
vt = np.concatenate(audio)
if S.get("bgm") == "cinematic":
    from bgm import make_cinematic
    mus = make_cinematic(len(vt) / sr + .1, sr, seed=S.get("music_seed", 7), bpm=S.get("bpm", 76))
else:
    mus = make_track(len(vt) / sr + .1, sr, bpm=S.get("bpm", 96), seed=S.get("music_seed", 7))
vt = duck_mix(vt, mus, sr, bed=S.get("bed", .07), ducked=S.get("ducked", .022))
ev = [(0.05, "impact", .5)] + [(bt["start"] - .15, "whoosh", .5) for bt in beats[1:]]
ev += [(bt["start"] + .35, "pop", .35, {"freq": 1000}) for bt in beats if bt["id"] in S.get("pops", ("encrypt", "packets", "server", "deliver", "read"))]
ev += [(beats[-1]["start"] + .2, "ding", .4)]
fx = sfx.render(ev, len(vt) / sr)[:len(vt)]; fx = np.pad(fx, (0, len(vt) - len(fx)))
vt = vt + fx * .45; vt = vt / max(1., np.max(np.abs(vt)) / .97)
sf.write(os.path.join(proj, "audio.wav"), vt.astype(np.float32), sr)
json.dump(dict(total=T, beats=beats), open(os.path.join(proj, "timeline.json"), "w"), indent=1)
print(f"{T:.1f}s", [(b["id"], round(b["start"], 1), round(b["dur"], 1)) for b in beats])
