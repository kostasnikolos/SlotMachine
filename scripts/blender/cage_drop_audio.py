"""
cage_drop_audio.py - the sound for the cage-drop clip, synthesised offline with the project's own synth
(scripts/ai/assetgen/synth.py) and layered with CC0 field recordings for what synthesis does worst: chain, steel
under load, impacts and an animal's throat (scripts/blender/audio_src/, sources and licences in docs/audio_provenance.md).

    python3 scripts/blender/cage_drop_audio.py        -> generated/blender/cage_drop/cage_drop.wav (48 kHz mono)

Beat times come from generated/blender/cage_drop/beats.json, written by cage_drop.py, so picture and sound cannot drift.
The design follows the dark set (docs/feel_design_plan.md section B): pressure and metal, nothing tonal and major-key;
no bubbles and no breathing anywhere (owner, 2026-12-19: "not scary"): the chain is the voice of the clip.
It drags, takes the load, grinds and screams, and is cut dead on the snap frame.
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "ai" / "assetgen"))
import synth as S  # noqa: E402

OUT = REPO / "generated" / "blender" / "cage_drop"
beats = json.loads((OUT / "beats.json").read_text())
JOLT, SNAP, IMPACT, LEV, DUR = beats["jolt"], beats["snap"], beats["impact"], beats["lev"], beats["dur"]
L = int(DUR * S.SR)
rng = np.random.default_rng(20261219)


def put(sig, t, gain=1.0):
    return S.at(sig * gain, max(0.0, t), L)


def ramp(points):
    """A gain curve through (time, value) points, one value per sample."""
    t = np.arange(L) / S.SR
    return np.interp(t, [p[0] for p in points], [p[1] for p in points]).astype(np.float32)


def metal(carrier, ratio, dur, index=6.0, curve=3.0):
    return S.fm(carrier, carrier * ratio, S.sweep(index, 0.05, dur), dur) * S.env(dur, 0.001, dur - 0.002, 1.0, curve)


SRC = Path(__file__).resolve().parent / "audio_src"       # CC0 field recordings, see docs/audio_provenance.md


def rec(name, speed=1.0, start=0.0, dur=None, lp=None, hp=None):
    """A recorded clip, played at `speed` (a number, or (from, to) for a glide): slower = lower and heavier."""
    with wave.open(str(SRC / (name + ".wav"))) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768.0
    x = x[int(start * S.SR):]
    n_out = int((dur if dur else len(x) / S.SR / (speed if np.isscalar(speed) else max(speed))) * S.SR)
    sp = np.full(n_out, float(speed), dtype=np.float64) if np.isscalar(speed) else np.linspace(speed[0], speed[1], n_out)
    pos = np.cumsum(sp)
    pos = pos[pos < len(x) - 1]
    y = np.interp(pos, np.arange(len(x)), x).astype(np.float32)
    if lp: y = S.biquad(y, "lowpass", lp)
    if hp: y = S.biquad(y, "highpass", hp)
    return S.fade_edges(S.normalise(y, 1.0), 8)


def shape(y, points):
    """Multiply a clip by a gain curve through (seconds, gain) points."""
    t = np.arange(len(y)) / S.SR
    return (y * np.interp(t, [q[0] for q in points], [q[1] for q in points])).astype(np.float32)


def chain_drag(t0, t1, rate0, rate1, gain0, gain1, low=1.0):
    """Heavy links dragged over a steel edge: irregular clanks, each a dull body with a rusty ring, over a grinding
    scrape that sticks and slips. rate = links per second, low < 1 pitches everything down (bigger chain)."""
    out = np.zeros(L, dtype=np.float32)
    t = t0
    while t < t1:
        k = (t - t0) / max(1e-6, t1 - t0)
        g = (gain0 + (gain1 - gain0) * k) * rng.uniform(0.45, 1.0)
        f = rng.uniform(260, 520) * low
        d = rng.uniform(0.05, 0.16)
        link = S.mix(metal(f, rng.choice([1.41, 1.59, 1.83, 2.37]), d, rng.uniform(4, 9), 2.2),
                     0.7 * metal(f * 0.37, 2.76, d * 1.6, 3.0, 1.8))
        thunk = S.osc(S.sweep(120 * low, 60 * low, 0.05), 0.05, "sine") * S.env(0.05, 0.002, 0.048, 1.0, 2.0)
        out += put(link, t, g) + put(thunk, t, g * 0.8)
        t += rng.exponential(1.0 / (rate0 + (rate1 - rate0) * k)) + 0.012
    n = int((t1 - t0) * S.SR)
    grit = S.biquad(S.noise(t1 - t0, rng, "white"), "bandpass", 1500.0 * low + 500.0 * S.osc(0.7, t1 - t0, "sine"), 2.2)
    steps = np.repeat(rng.uniform(0.0, 1.0, n // 900 + 2) ** 2.5, 900)[:n].astype(np.float32)      # stick-slip
    grit = grit[:n] * steps * np.linspace(gain0, gain1, n, dtype=np.float32)
    out += put(S.fade_edges(grit, 6), t0, 0.5)
    return out


def shriek(t, dur, f0, f1, gain):
    """Steel under load: a thin, bowed scream with a wavering pitch."""
    n = S.noise(dur, rng, "white")
    f = S.sweep(f0, f1, dur) * (1 + 0.03 * S.osc(rng.uniform(5, 9), dur, "sine"))
    y = S.biquad(n, "bandpass", f, 34.0) + 0.5 * S.biquad(n, "bandpass", f * 1.52, 30.0)
    y = y * S.env(dur, dur * 0.35, dur * 0.62, 1.0, 1.4)
    return put(S.normalise(y, 1.0), t, gain)


parts = []

# 1. dread, not water: a low cluster a semitone apart that beats against itself, over a slow sub pulse
bed = S.biquad(S.noise(DUR, rng, "brown"), "lowpass", 110.0)
bed = S.normalise(bed, 1.0) * ramp([(0, 0.14), (SNAP - 0.1, 0.2), (SNAP, 0.0), (SNAP + 0.5, 0.36), (IMPACT, 0.46), (IMPACT + 0.4, 0.16), (DUR, 0.24)])
cluster = (S.osc(55.0, DUR, "saw") + S.osc(58.27, DUR, "saw") + 0.6 * S.osc(82.4, DUR, "tri"))
cluster = S.biquad(cluster, "lowpass", ramp([(0, 160), (SNAP, 520), (SNAP + 0.01, 140), (IMPACT, 420), (IMPACT + 0.3, 150), (DUR, 380)]), 1.2)
cluster *= ramp([(0, 0.05), (JOLT, 0.09), (SNAP - 0.02, 0.22), (SNAP, 0.0), (SNAP + 0.6, 0.12), (IMPACT, 0.2), (IMPACT + 0.3, 0.07), (DUR, 0.16)])
pulse = np.zeros(L, dtype=np.float32)                       # a heartbeat that quickens toward the snap
t = 0.25; gap = 0.78
while t < SNAP - 0.15:
    for dt, g in ((0.0, 1.0), (0.17, 0.7)):
        pulse += put(S.osc(S.sweep(62, 34, 0.16), 0.16, "sine") * S.env(0.16, 0.006, 0.15, 1.0, 2.0), t + dt, g)
    t += gap; gap = max(0.36, gap * 0.86)
parts += [bed, cluster, pulse * 0.42]

# 2. the chain: dragging over the edge from the first frame, heavier and faster as the load comes on
parts.append(chain_drag(0.05, JOLT - 0.02, 5.0, 11.0, 0.06, 0.1))
parts.append(put(shape(rec("chain_heavy", 0.7, 0.2, JOLT), [(0, 0.5), (JOLT - 0.1, 1.0), (JOLT, 1.0)]), 0.0, 0.5))
parts.append(put(shape(rec("chain_anchor", 0.55, 0.0, JOLT, lp=2500), [(0, 0.3), (JOLT, 0.8)]), 0.0, 0.22))

# 3. the first hit: the slack is gone. One huge clank, the cage rings, then the chain only grinds and screams
parts.append(put(metal(196, 1.617, 0.9, 9.0, 1.8), JOLT, 0.6))
parts.append(put(metal(98, 2.41, 1.3, 4.0, 1.6), JOLT + 0.006, 0.4))
parts.append(put(S.osc(S.sweep(70, 30, 0.45), 0.45, "sine") * S.env(0.45, 0.004, 0.44, 1.0, 1.6), JOLT, 0.85))
parts.append(put(rec("metal_hit_0", 0.6), JOLT, 0.8))
parts.append(put(rec("metal_stomp", 0.5), JOLT + 0.004, 0.7))
parts.append(chain_drag(JOLT + 0.12, SNAP - 0.03, 9.0, 26.0, 0.04, 0.16, low=0.8))
tn = SNAP - JOLT - 0.1
parts.append(put(shape(rec("chain_heavy", (0.75, 1.5), 2.4, tn), [(0, 0.35), (tn, 1.0)]), JOLT + 0.1, 0.62))
parts.append(put(shape(rec("metal_creak", (0.45, 0.95), 1.0, tn), [(0, 0.3), (tn * 0.8, 1.0), (tn, 1.0)]), JOLT + 0.1, 0.6))
parts.append(put(shape(rec("metal_creak", (1.3, 2.6), 3.0, tn, hp=900), [(0, 0.0), (tn * 0.4, 0.4), (tn, 1.0)]), JOLT + 0.1, 0.3))
cd = SNAP - JOLT - 0.1
groan = S.biquad(S.osc(S.sweep(52, 97, cd), cd, "saw"), "bandpass", S.sweep(240, 760, cd), 7.0)
slip = 0.45 + 0.55 * S.osc(S.sweep(9, 41, cd), cd, "square")
parts.append(put(S.fade_edges(groan * slip * np.linspace(0.2, 1.0, len(groan), dtype=np.float32) ** 1.3, 10), JOLT + 0.08, 0.5))
parts.append(shriek(JOLT + 0.25, cd - 0.18, 1900, 3400, 0.16))
parts.append(shriek(SNAP - 0.42, 0.4, 2700, 5200, 0.22))

# 4. the snap: everything above is cut dead on the frame. A gunshot crack, then nothing but the weight going
click = S.biquad(S.noise(0.01, rng, "white"), "highpass", 1800.0) * S.env(0.01, 0.0004, 0.0095, 1.0, 1.0)
crack = S.mix(metal(1320, 1.593, 0.22, 11.0, 3.2), 0.7 * metal(2610, 1.31, 0.12, 6.0, 3.4), 0.8 * metal(540, 2.13, 0.3, 8.0, 2.6))
blast = S.biquad(S.noise(0.2, rng, "white"), "lowpass", S.sweep(6000, 300, 0.2)) * S.env(0.2, 0.001, 0.198, 1.0, 2.6)
drop = S.osc(S.sweep(66, 22, 1.5), 1.5, "sine") * S.env(1.5, 0.004, 1.48, 1.0, 1.3)

# 5. the fall: the loose end whips and drags behind, the water roars, steel screams as the pressure takes it
fd = IMPACT - SNAP
whip = chain_drag(SNAP + 0.42, IMPACT - 0.25, 17.0, 7.0, 0.3, 0.12, low=0.7)
roar = S.biquad(S.noise(fd, rng, "white"), "lowpass", np.interp(np.arange(int(fd * S.SR)) / S.SR, [0, 0.45, fd * 0.6, fd], [120, 500, 1500, 2200]))
roar = S.normalise(roar, 1.0) * np.interp(np.arange(len(roar)) / S.SR, [0, 0.3, 0.9, fd - 0.03, fd], [0, 0.0, 0.5, 1.0, 0.0]).astype(np.float32)
sink_f = S.sweep(88, 29, fd)
sink = (S.osc(sink_f, fd, "saw") + S.osc(sink_f * 1.06, fd, "saw"))                    # a falling minor second
sink = S.biquad(sink, "lowpass", 300.0) * np.interp(np.arange(int(fd * S.SR)) / S.SR, [0, 0.35, 0.8, fd - 0.04, fd], [0, 0.0, 0.5, 0.9, 0.0]).astype(np.float32)
wd = fd - 0.7
real_whip = shape(rec("chain_anchor", (1.25, 0.6), 1.0, wd), [(0, 0.0), (0.12, 1.0), (wd * 0.5, 0.55), (wd, 0.25)])
hull = [put(rec("metal_creak", 0.32, 2.0, 1.5, lp=1800), SNAP + 1.3, 0.55), put(rec("metal_creak", 0.26, 4.5, 1.6, lp=1500), SNAP + 2.4, 0.6)]
fall = [whip * 0.4, put(real_whip, SNAP + 0.4, 0.4), *hull, put(roar, SNAP, 0.26), put(sink, SNAP, 0.3),
        shriek(SNAP + 1.2, 1.0, 1400, 700, 0.14), shriek(SNAP + 2.3, 1.2, 2300, 900, 0.18)]
for t, g, f0 in ((SNAP + 1.5, 0.5, 92), (SNAP + 2.7, 0.45, 74)):
    g1 = S.osc(S.sweep(f0, f0 * 0.3, 0.85), 0.85, "tri") * S.env(0.85, 0.05, 0.78, 0.8, 1.4)
    plate = S.biquad(S.noise(0.5, rng, "white"), "bandpass", S.sweep(420, 120, 0.5), 6.0) * S.env(0.5, 0.02, 0.46, 0.5, 2.0)
    fall.append(put(S.mix(g1, plate), t, g))

# 6. the floor: the whole weight at once, the frame rings, the chain piles down onto the roof link by link
hit = S.osc(S.sweep(60, 19, 1.6), 1.6, "sine") * S.env(1.6, 0.003, 1.58, 1.0, 1.3)
crunch = S.biquad(S.noise(0.8, rng, "white"), "lowpass", S.sweep(3000, 100, 0.8)) * S.env(0.8, 0.002, 0.79, 1.0, 1.7)
clang = S.mix(metal(172, 1.483, 2.2, 7.0, 1.6), 0.6 * metal(331, 1.71, 1.4, 5.0, 2.0), 0.4 * metal(74, 2.76, 2.4, 3.0, 1.4))
floor = [put(hit, IMPACT, 1.0), put(crunch, IMPACT + 0.004, 0.8), put(clang, IMPACT + 0.006, 0.25),
         put(rec("metal_impact", 0.5), IMPACT, 1.0), put(rec("metal_hit_1", 0.42), IMPACT + 0.01, 0.7),
         put(shape(rec("chain_heavy", (1.1, 0.5), 4.0, 1.3), [(0, 1.0), (0.5, 0.5), (1.3, 0.0)]), IMPACT + 0.12, 0.5),
         put(metal(172, 1.483, 1.0, 4.0, 2.0), IMPACT + 0.31, 0.2),
         chain_drag(IMPACT + 0.1, IMPACT + 1.05, 16.0, 3.0, 0.1, 0.03, low=0.7)]

# 7. then it is quiet enough to hear that something else is down here
ld = DUR - LEV
mf = S.sweep(44, 31, ld) * (1 + 0.02 * S.osc(0.8, ld, "sine"))
growl = S.osc(mf, ld, "saw") + 0.8 * S.osc(mf * 1.059, ld, "saw") + 0.5 * S.osc(mf * 0.5, ld, "sine")
growl = S.biquad(growl, "lowpass", S.sweep(180, 520, ld), 2.5) * (0.55 + 0.45 * S.osc(S.sweep(17, 29, ld), ld, "tri"))   # the rattle in its throat
throat = S.biquad(S.noise(ld, rng, "brown"), "bandpass", S.sweep(300, 170, ld), 5.0)
swell = np.interp(np.arange(int(ld * S.SR)) / S.SR, [0, ld * 0.5, ld - 0.2, ld], [0, 0.7, 1.0, 0.0]).astype(np.float32)
animal = rec("growl", 0.34, 0.0, ld, lp=1400)                                          # a real growl at a third of its speed: something far too big
cry = rec("whalesong", 0.5, 0.0, ld, lp=900)
lev = [put(S.normalise(growl, 1.0) * swell, LEV, 0.7), put(S.normalise(throat, 1.0) * swell, LEV, 0.25),
       put(animal * swell[:len(animal)], LEV, 1.0), put(cry * swell[:len(cry)], LEV, 0.3),
       shriek(LEV + 0.5, ld - 0.7, 520, 380, 0.07)]                                    # a far, whale-wrong cry over it
far = np.zeros(L, dtype=np.float32)                         # single links still settling in the dark
for t in (IMPACT + 1.5, IMPACT + 2.2, IMPACT + 2.6):
    far += put(metal(rng.uniform(280, 420), 1.59, 0.25, 5.0, 2.4), t, 0.07)

# 7b. mid-fall it goes by underneath: a short, close growl and the water it pushes, swelling to the pass and gone
if "under" in beats:
    U = beats["under"]
    g_ = shape(rec("growl", 0.42, 0.3, 1.7, lp=1500), [(0, 0.0), (0.75, 1.0), (1.7, 0.0)])
    push = S.biquad(S.noise(1.5, rng, "brown"), "lowpass", S.sweep(140, 420, 1.5))
    push = shape(S.normalise(push, 1.0), [(0, 0.0), (0.7, 1.0), (1.5, 0.0)])
    lev += [put(g_, U - 0.75, 0.85), put(push, U - 0.7, 0.5)]

before = S.mix(*parts, length=L)
before *= ramp([(0, 1), (SNAP - 0.004, 1), (SNAP, 0), (DUR, 0)])        # the cut: nothing of the chain survives the snap
real_crack = shape(rec("metal_hit_0", 1.7, 0.0, 0.3, hp=700), [(0, 1.0), (0.06, 0.5), (0.3, 0.0)])
snap = S.mix(put(click, SNAP, 1.0), put(crack, SNAP + 0.002, 0.55), put(real_crack, SNAP, 0.9), put(blast, SNAP + 0.002, 0.8), put(drop, SNAP + 0.26, 0.9), length=L)
dry = S.mix(before, snap, *fall, *floor, *lev, far, length=L)
# the silence after the crack is part of the hit: 0.24 s where only its tail is left
dry *= ramp([(0, 1), (SNAP + 0.05, 1), (SNAP + 0.09, 0.2), (SNAP + 0.24, 0.2), (SNAP + 0.3, 1), (DUR, 1)])
wet = S.convolve(dry, S.reverb_ir(3.2, rng, 3200.0, 500.0), 0.2)[:L]
# the dark closes over it: the top of the spectrum goes first
wet *= ramp([(0, 0), (0.05, 1), (DUR - 0.3, 1), (DUR, 0)])
out = S.normalise(np.tanh(wet * 1.6), 0.89)

OUT.mkdir(parents=True, exist_ok=True)
with wave.open(str(OUT / "cage_drop.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(S.SR)
    w.writeframes((np.clip(out, -1, 1) * 32767).astype("<i2").tobytes())
rms = lambda a, b: 20 * np.log10(np.sqrt(np.mean(out[int(a * S.SR):int(b * S.SR)] ** 2)) + 1e-9)
print("WROTE", OUT / "cage_drop.wav", "%.2fs" % (len(out) / S.SR), "peak %.2f" % np.max(np.abs(out)),
      "rms dB  drag %.1f  tension %.1f  crack %.1f  hush %.1f  fall %.1f  impact %.1f  after %.1f  growl %.1f" % (
          rms(0, JOLT), rms(SNAP - 0.4, SNAP), rms(SNAP, SNAP + 0.05), rms(SNAP + 0.1, SNAP + 0.24), rms(SNAP + 1, IMPACT - 0.2),
          rms(IMPACT, IMPACT + 0.4), rms(IMPACT + 0.9, LEV), rms(DUR - 1.2, DUR - 0.3)))
