"""Procedural, copyright-free cinematic/nature-documentary background music.
make_cinematic(seconds, sr, seed) -> mono float array in [-1, 1].
Warm detuned pads, low strings, celesta-like arpeggio, soft pulse, simple reverb."""
import numpy as np

def _f(m): return 440.0 * 2 ** ((m - 69) / 12)

PROGS = [
    [(48, 55, 59, 64), (45, 52, 55, 60), (41, 48, 52, 57), (43, 50, 55, 59)],  # Cmaj7 Am7 Fmaj7 G
    [(45, 52, 57, 60), (41, 48, 53, 57), (48, 55, 60, 64), (43, 50, 55, 62)],  # Am F C G
    [(50, 57, 60, 65), (46, 53, 58, 62), (41, 48, 53, 57), (48, 55, 60, 64)],  # Dm Bb F C
    [(40, 47, 52, 55), (48, 55, 60, 64), (43, 50, 55, 59), (50, 57, 62, 66)],  # Em C G D
]

def _reverb(x, sr, secs=2.6, mix=.32, seed=1):
    rng = np.random.default_rng(seed); L = int(secs * sr); t = np.arange(L) / sr
    ir = rng.standard_normal(L) * np.exp(-t * 3.2); ir[:int(.012 * sr)] = 0
    ir = np.convolve(ir, np.ones(6) / 6, mode="same")  # darken
    ir /= np.sqrt(np.sum(ir ** 2))
    n = len(x) + L; N = 1 << (n - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(ir, N), N)[:len(x)]
    return (1 - mix) * x + mix * wet * .9

def make_cinematic(seconds, sr=24000, seed=0, bpm=76):
    rng = np.random.default_rng(seed); prog = PROGS[seed % len(PROGS)]
    n = int(seconds * sr); out = np.zeros(n); beat = 60 / bpm; ch_len = beat * 8  # one chord per 2 bars
    nch = int(seconds / ch_len) + 2
    for c in range(nch):
        chord = prog[c % 4]; s0 = int(c * ch_len * sr)
        if s0 >= n: break
        L = min(n - s0, int((ch_len + 1.5) * sr)); t = np.arange(L) / sr
        env = np.minimum(1, t / 1.6) * np.clip((ch_len + 1.5 - t) / 1.5, 0, 1)
        pad = np.zeros(L)
        for m in chord[1:]:
            for det in (-.09, 0, .1):  # detuned voices (cents-ish)
                f = _f(m + 12) * (1 + det / 100 * 6)
                for h, a in ((1, 1), (2, .45), (3, .22), (4, .12), (5, .06)):
                    pad += a * np.sin(2 * np.pi * f * h * t + rng.random() * 6)
        lfo = 1 + .15 * np.sin(2 * np.pi * .18 * t + c)
        out[s0:s0 + L] += .010 * pad * env * lfo
        fb = _f(chord[0] - 12)  # low strings
        out[s0:s0 + L] += .11 * (np.sin(2 * np.pi * fb * t) + .3 * np.sin(4 * np.pi * fb * t)) * env
        # celesta arpeggio (8th notes) from the 2nd chord on, so the intro breathes
        if c >= 1:
            pat = [0, 1, 2, 3, 2, 1, 3, 2] * 2
            for i in range(16):
                ps = s0 + int(i * beat / 2 * sr)
                if ps >= n or (i % 4 == 3 and rng.random() < .4): continue
                m = chord[1 + pat[i] % 3] + 24; f = _f(m)
                Lp = min(int(1.2 * sr), n - ps); tt = np.arange(Lp) / sr
                tone = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 4) + .35 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 9) + .2 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt * 6)
                out[ps:ps + Lp] += .045 * tone * np.minimum(1, tt / .004)
        # soft cinematic pulse (low thump on beat 1 and 5 of each chord)
        if c >= 2:
            for k in (0, 4):
                ps = s0 + int(k * beat * sr)
                if ps >= n: continue
                Lp = min(int(.5 * sr), n - ps); tt = np.arange(Lp) / sr
                out[ps:ps + Lp] += .22 * np.sin(2 * np.pi * (42 + 40 * np.exp(-tt * 18)) * tt) * np.exp(-tt * 7)
    out = _reverb(out, sr, seed=seed + 1)
    fade = int(1.2 * sr); out[:fade] *= np.linspace(0, 1, fade); out[-fade:] *= np.linspace(1, 0, fade)
    return out / (np.max(np.abs(out)) + 1e-9)
