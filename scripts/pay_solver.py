"""pay_solver.py - the return of each mode split by the depth it was paid at. A win is linear in DEPTH_PAY[depth]
(config/features.py G), so one run says what every mode would return under any DEPTH_PAY, without simulating again.
    python scripts/pay_solver.py [scale]     scale 1 = about a minute (default), 4 = four times the rounds
Prints R[mode][depth] = points of RTP paid at that depth per unit of DEPTH_PAY, with standard errors."""
import json
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slot_engine.config import features as FEAT  # noqa: E402
from slot_engine.config.symbols import FeatureBuyType  # noqa: E402
from slot_engine.core.rng import SlotRNG  # noqa: E402
from slot_engine.core.state_machine import SlotStateMachine  # noqa: E402

JOBS = {"NONE": (60, 25_000), "XBET_SONAR_2X": (30, 12_000), "STANDARD_BONUS_100X": (20, 600), "ULTRA_BONUS_350X": (20, 600)}


def work(a):
    mode, seed, n = a
    sm = SlotStateMachine(rng=SlotRNG(seed=seed)); lv = [0.0] * 6; bet = capped = 0.0
    for _ in range(n):
        o = sm.execute_spin(1.0, feature_buy=FeatureBuyType[mode]); bet += o.bet
        x = [0.0] * 6; crushed = False
        for e in o.events:
            if e.event_type == "WIN_EVALUATION":
                x[e.data["pay_level"]] += e.data["step_payout"]
            elif e.event_type == "PRESSURE_CRUSH":
                crushed = True
        if o.max_win_capped:                      # not linear: the cap is what it paid
            capped += o.total_payout
        elif not crushed:
            for i in range(6):
                lv[i] += x[i] / FEAT.DEPTH_PAY[i]
    return mode, [100 * v / bet for v in lv] + [100 * capped / bet]


if __name__ == "__main__":
    k = float(sys.argv[1]) if len(sys.argv) > 1 else 1
    jobs = [(m, 50_000 + 1000 * i + s, int(n)) for i, (m, (w, n)) in enumerate(JOBS.items()) for s in range(int(w * k))]
    with Pool(10) as p:
        res = p.map(work, jobs, chunksize=1)
    out = {}
    for m in JOBS:
        r = [x for mm, x in res if mm == m]; out[m] = [st.mean(c) for c in zip(*r)]
        now = [sum(a * b for a, b in zip(x[:6], FEAT.DEPTH_PAY)) + x[6] for x in r]
        print(f"{m:<20} now {st.mean(now):6.2f} +/-{st.stdev(now)/len(now)**.5:.2f}   per depth L0..L5, cap: " + "  ".join(f"{v:.2f}" for v in out[m]))
    json.dump(out, open("/tmp/pay_solver.json", "w"))
