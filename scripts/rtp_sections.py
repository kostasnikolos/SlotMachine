"""rtp_sections.py - where every mode's RTP comes from, section by section. Reads the event timelines of simulated rounds.
    python scripts/rtp_sections.py [scale] [--md]      scale 1 = about a minute; writes artifacts/rtp_sections.json

Three views of the same money, in points of RTP (100 x paid / cost):
  depth       the level each winning step was paid at; these add up to the mode's RTP (with the capped rounds)
  chain       what started the chain a step belongs to: the drop, the Leviathan's help, the Undertow; these add up too
  multiplier  what would be missing if that one multiplier were x1 on the very same boards; these overlap (a win can
              carry several) and do NOT add up"""
import json
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from slot_engine.config import features as F  # noqa: E402
from slot_engine.config.symbols import FeatureBuyType  # noqa: E402
from slot_engine.core.rng import SlotRNG  # noqa: E402
from slot_engine.core.state_machine import SlotStateMachine  # noqa: E402

JOBS = {"NONE": (60, 25_000), "XBET_SONAR_2X": (30, 12_000), "STANDARD_BONUS_100X": (20, 700), "ULTRA_BONUS_350X": (20, 500), "MYSTERY_BUY_200X": (20, 600)}
KEYS = [f"depth_{i}" for i in range(6)] + ["capped", "chain_drop", "chain_strike", "chain_undertow", "mult_vents", "mult_level", "mult_lure"]
BANDS = [0, 0.1, 1, 5, 20, 100, 1e9]


def work(a):
    mode, seed, n = a
    sm = SlotStateMachine(rng=SlotRNG(seed=seed)); t = dict.fromkeys(KEYS, 0.0); bet = 0.0
    band_n, band_v, reach, hits, spins = [0] * 7, [0.0] * 7, [0] * 6, 0, 0
    for _ in range(n):
        o = sm.execute_spin(1.0, feature_buy=FeatureBuyType[mode]); bet += o.bet; x = dict.fromkeys(KEYS, 0.0)
        src, vents, start, top, crushed = "drop", {}, None, 0, False
        for e in o.events:
            k, d = e.event_type, e.data
            if k == "SPIN_STARTED":
                src, vents = "drop", {}; spins += 1
                start = int(d["depth_level"]) if start is None else start; top = max(top, int(d["depth_level"]))
            elif k == "CREATURE_LIFELINE_STRIKE":
                src = "strike"
            elif k == "UNDERTOW":
                src = "undertow"
            elif k == "PRESSURE_CRUSH":
                crushed = True
            elif k == "VENTS_ERUPTED":
                vents = {int(c): m for c, m in d["active_vents"].items()}
            elif k == "WIN_EVALUATION":
                p, lv = d["step_payout"], d["pay_level"]
                x[f"depth_{lv}"] += p; x["chain_" + src] += p
                x["mult_lure"] += p * (1 - 1 / d["lure_multiplier"])
                level = 2 if lv == 5 else 1
                if lv > start:
                    level = max(level, min(F.PRESSURE_CAP, 1 + F.PRESSURE_PER_LEVEL * (lv - start)))
                flat = sum(w["payout"] for w in d["wins"])
                x["mult_level"] += p - flat / level * d["lure_multiplier"]          # depth multiplier, the Core's x2 and the Hunger
                share = 0.0
                for w in d["wins"]:
                    f = 1
                    for c, m in vents.items():
                        f *= m if c < w["reels"] else 1
                    share += w["payout"] * (1 - 1 / f)
                x["mult_vents"] += p * share / flat
                vents = {}
        if o.max_win_capped:
            t["capped"] += o.total_payout
        elif not crushed:
            for k in KEYS:
                t[k] += x[k]
        v = o.total_payout / o.bet; hits += v > 0; reach[top] += 1
        b = 0 if v <= 0 else 1 + next(i for i in range(6) if BANDS[i] <= v < BANDS[i + 1]); band_n[b] += 1; band_v[b] += o.total_payout
    return mode, n, bet, t, band_n, band_v, reach, hits, spins


def main():
    k = next((float(a) for a in sys.argv[1:] if a[0] != "-"), 1.0)
    jobs = [(m, 700_000 + 1000 * i + s, n) for i, (m, (w, n)) in enumerate(JOBS.items()) for s in range(int(w * k))]
    with Pool(10) as p:
        res = p.map(work, jobs, chunksize=1)
    out = {}
    for m in JOBS:
        R = [r for r in res if r[0] == m]; bet = sum(r[2] for r in R); N = sum(r[1] for r in R)
        per = [100 * sum(r[5]) / r[2] for r in R]
        o = out[m] = {"rounds": N, "rtp": 100 * sum(sum(r[5]) for r in R) / bet, "se": st.stdev(per) / len(per) ** 0.5, "hit": 100 * sum(r[7] for r in R) / N, "spins": sum(r[8] for r in R) / N}
        o.update({key: 100 * sum(r[3][key] for r in R) / bet for key in KEYS})
        o["bands"] = [[100 * sum(r[4][i] for r in R) / N, 100 * sum(r[5][i] for r in R) / bet] for i in range(7)]
        o["reach"] = [100 * sum(r[6][i] for r in R) / N for i in range(6)]
    (ROOT / "artifacts/rtp_sections.json").write_text(json.dumps(out, indent=1))
    M = list(JOBS); print("| | " + " | ".join(M) + " |\n|" + " --- |" * (len(M) + 1))
    for key in ["rounds", "rtp", "se", "hit", "spins"] + KEYS:
        print(f"| {key} | " + " | ".join(f"{out[m][key]:,.0f}" if key == "rounds" else f"{out[m][key]:.2f}" for m in M) + " |")
    for i, nm in enumerate(["0", "<0.1x", "0.1-1x", "1-5x", "5-20x", "20-100x", "100x+"]):
        print(f"| band {nm} (% rounds / pts) | " + " | ".join(f"{out[m]['bands'][i][0]:.2f} / {out[m]['bands'][i][1]:.2f}" for m in M) + " |")
    for i in range(6):
        print(f"| deepest L{i} % | " + " | ".join(f"{out[m]['reach'][i]:.3f}" for m in M) + " |")


if __name__ == "__main__":
    main()
