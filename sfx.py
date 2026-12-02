"""Procedural (copyright-free) sound effects."""
import numpy as np
SR = 24000
_rng = np.random.default_rng(7)

def _t(sec): return np.arange(int(sec * SR)) / SR

def whoosh(sec=0.35):
    t = _t(sec); n = _rng.standard_normal(len(t))
    # band-pass-ish sweep: moving average of decreasing width
    out = np.zeros_like(n)
    for i, w in enumerate(np.linspace(40, 4, 6)):
        k = int(w); out += np.convolve(n, np.ones(k) / k, mode="same") * (i + 1) / 6
    env = np.sin(np.pi * np.clip(t / sec, 0, 1)) ** 2
    return 0.5 * out * env / (np.max(np.abs(out)) + 1e-9)

def impact(sec=0.45):
    t = _t(sec)
    body = np.sin(2 * np.pi * (45 + 120 * np.exp(-t * 25)) * t) * np.exp(-t * 9)
    click = _rng.standard_normal(len(t)) * np.exp(-t * 80) * 0.4
    return 0.9 * (body + click)

def pop(freq=900, sec=0.09):
    t = _t(sec)
    return 0.45 * np.sin(2 * np.pi * (freq * (1 + 0.6 * np.exp(-t * 60))) * t) * np.exp(-t * 45)

def tick(sec=0.025):
    t = _t(sec)
    return 0.25 * np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 220)

def swish(sec=0.22):
    t = _t(sec); n = _rng.standard_normal(len(t)); n = np.diff(np.concatenate([[0], n]))
    return 0.22 * n * np.sin(np.pi * t / sec) ** 2

def ding(sec=0.9):
    t = _t(sec); out = np.zeros_like(t)
    for f, a in ((1318.5, 1), (1975.5, .5), (2637, .25)):
        out += a * np.sin(2 * np.pi * f * t)
    return 0.32 * out * np.exp(-t * 5)

def riser(sec=0.8):
    t = _t(sec); n = _rng.standard_normal(len(t))
    n = np.convolve(n, np.ones(6) / 6, mode="same")
    return 0.3 * n * (t / sec) ** 2

def clock(freq=1800, sec=0.06):
    """woody clock tick (tick = high freq, tock = lower)"""
    t = _t(sec); n = _rng.standard_normal(len(t)) * np.exp(-t * 400) * .5
    return 0.5 * (np.sin(2 * np.pi * freq * t) * np.exp(-t * 120) + n)

def heartbeat(sec=0.42):
    """low double thump for tension"""
    t = _t(sec); out = np.zeros_like(t)
    for t0, a in ((0, 1), (.16, .7)):
        tt = np.clip(t - t0, 0, None)
        out += a * (t >= t0) * np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 18)
    return 0.8 * out

BANK = dict(whoosh=whoosh, impact=impact, pop=pop, tick=tick, swish=swish, ding=ding, riser=riser, clock=clock, heartbeat=heartbeat)

def render(events, total_sec):
    """events: list of (time_sec, name, gain[, kwargs])"""
    out = np.zeros(int(total_sec * SR) + SR)
    for ev in events:
        t0, name, g = ev[0], ev[1], ev[2]
        s = BANK[name](**(ev[3] if len(ev) > 3 else {}))
        i = int(max(0, t0) * SR); j = min(len(out), i + len(s))
        out[i:j] += g * s[:j - i]
    return out[:int(total_sec * SR)]
