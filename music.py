"""Procedural, copyright-free lo-fi/corporate background track."""
import numpy as np

def _note(m): return 440.0 * 2 ** ((m - 69) / 12)

PROGS = [
    [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)],  # Am F C G
    [(48, 52, 55), (55, 59, 62), (57, 60, 64), (53, 57, 60)],  # C G Am F
    [(50, 53, 57), (55, 59, 62), (48, 52, 55), (57, 60, 64)],  # Dm G C Am
]

def make_track(seconds, sr=24000, bpm=96, seed=0):
    rng = np.random.default_rng(seed)
    prog = PROGS[seed % len(PROGS)]
    n = int(seconds * sr); out = np.zeros(n)
    beat = 60 / bpm; bar = beat * 4
    t_all = np.arange(n) / sr
    # pad chords (soft saw-ish via few harmonics, slow attack)
    for b in range(int(seconds / bar) + 1):
        chord = prog[b % 4]; s0 = int(b * bar * sr); s1 = min(n, int((b + 1) * bar * sr))
        if s0 >= n: break
        t = np.arange(s1 - s0) / sr
        env = np.minimum(1, t / 0.4) * np.minimum(1, (bar - t) / 0.3)
        seg = np.zeros_like(t)
        for m in chord:
            f = _note(m)
            for h, a in ((1, 1), (2, .35), (3, .12)):
                seg += a * np.sin(2 * np.pi * f * h * t + rng.random() * 6)
        out[s0:s1] += 0.05 * seg * env
        # bass
        fb = _note(chord[0] - 12)
        out[s0:s1] += 0.16 * np.sin(2 * np.pi * fb * t) * env
        # arpeggio plucks, 8th notes
        for i in range(8):
            ps = s0 + int(i * beat / 2 * sr)
            if ps >= n: break
            m = chord[[0, 1, 2, 1, 0, 2, 1, 2][i]] + 12
            L = min(int(0.35 * sr), n - ps); tt = np.arange(L) / sr
            out[ps:ps + L] += 0.07 * np.sin(2 * np.pi * _note(m) * tt) * np.exp(-tt * 9)
    # drums
    for k in range(int(seconds / beat) + 1):
        ps = int(k * beat * sr)
        if ps >= n: break
        if k % 2 == 0:  # kick on 1 and 3
            L = min(int(.25 * sr), n - ps); tt = np.arange(L) / sr
            out[ps:ps + L] += 0.35 * np.sin(2 * np.pi * (50 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14)
        else:  # soft snare/clap
            L = min(int(.18 * sr), n - ps); tt = np.arange(L) / sr
            out[ps:ps + L] += 0.08 * rng.standard_normal(L) * np.exp(-tt * 22)
        for off in (0, .5):  # hats
            hs = int((k + off) * beat * sr)
            if hs >= n: continue
            L = min(int(.05 * sr), n - hs); tt = np.arange(L) / sr
            noise = rng.standard_normal(L); noise = np.diff(np.concatenate([[0], noise]))
            out[hs:hs + L] += 0.025 * noise * np.exp(-tt * 70)
    # fades + normalize
    fade = int(1.0 * sr)
    out[:fade] *= np.linspace(0, 1, fade); out[-fade:] *= np.linspace(1, 0, fade)
    return out / (np.max(np.abs(out)) + 1e-9)

def duck_mix(voice, music, sr=24000, bed=0.16, ducked=0.07):
    """Mix voice over music; music dips while voice is present."""
    music = music[:len(voice)]
    env = np.abs(voice)
    win = int(0.15 * sr); env = np.convolve(env, np.ones(win) / win, mode="same")
    active = (env > 0.01).astype(float)
    sm = int(0.25 * sr); active = np.convolve(active, np.ones(sm) / sm, mode="same")
    gain = bed - (bed - ducked) * np.clip(active, 0, 1)
    mix = voice + music * gain
    return mix / max(1.0, np.max(np.abs(mix)) / 0.97)
