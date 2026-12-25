"""round_profile.py - what a round FEELS like, per mode: spins, winning steps, chain length, how big the wins are, and
where the return comes from. RTP says what a mode pays; this says whether it plays as a few strong hits or endless dust.
    python scripts/round_profile.py [rounds_per_worker] [MODE ...]      (default 300, both bonuses)

Every winning step is credited to what started its chain: the drop itself, a lifeline strike, or an undertow."""
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slot_engine.config.symbols import FeatureBuyType  # noqa: E402
from slot_engine.core.rng import SlotRNG  # noqa: E402
from slot_engine.core.state_machine import SlotStateMachine  # noqa: E402

WORKERS = 10
MODES = ["STANDARD_BONUS_100X", "ULTRA_BONUS_350X"]


def work(a):
    mode, seed, n = a
    sm = SlotStateMachine(rng=SlotRNG(seed=seed)); out = []
    for _ in range(n):
        o = sm.execute_spin(1.0, feature_buy=FeatureBuyType[mode])
        spins = steps = strikes = unders = dead = levels = 0
        src, by_src, pays, spin_pays, won = "drop", {"drop": 0.0, "strike": 0.0, "undertow": 0.0}, [], [], False
        n_src = {"drop": 0, "strike": 0, "undertow": 0}; cur = 0.0
        for e in o.events:
            t, d = e.event_type, e.data
            if t == "SPIN_STARTED":
                if spins:
                    spin_pays.append(cur)
                spins += 1; src = "drop"; cur = 0.0
            elif t == "CREATURE_LIFELINE_STRIKE":
                strikes += 1; src = "strike"
            elif t == "UNDERTOW":
                unders += 1; src = "undertow"
            elif t == "LEVEL_UP":
                levels += 1
            elif t == "WIN_EVALUATION":
                steps += 1; x = d["step_payout"] / o.bet
                pays.append(x); by_src[src] += x; n_src[src] += 1; cur += x
        spin_pays.append(cur)
        out.append((o.total_payout / o.bet, spins, steps, strikes, unders, levels, by_src, n_src, pays, spin_pays))
    return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    for mode in (sys.argv[2:] or MODES):
        with Pool(WORKERS) as p:
            R = [r for b in p.map(work, [(mode, 9000 + i, n) for i in range(WORKERS)]) for r in b]
        N = len(R); pay = sorted(r[0] for r in R); tot = sum(pay)
        spins = [r[1] for r in R]; steps = [r[2] for r in R]; q = lambda v, f: sorted(v)[int(len(v) * f)]
        sp = [x for r in R for x in r[9]]; stp = [x for r in R for x in r[8]]
        print(f"\n{mode}  ({N} rounds)")
        print(f"  return     {100*tot/N:.1f}% of cost   median {st.median(pay):.2f}x   p90 {q(pay,.9):.2f}x   p99 {q(pay,.99):.2f}x")
        print(f"  round >=1x {100*sum(x>=1 for x in pay)/N:.1f}%   >=2x {100*sum(x>=2 for x in pay)/N:.1f}%   >=5x {100*sum(x>=5 for x in pay)/N:.2f}%   >=10x {100*sum(x>=10 for x in pay)/N:.2f}%")
        print(f"  spins      mean {st.mean(spins):.1f}  p90 {q(spins,.9)}  max {max(spins)}   level-ups {st.mean(r[5] for r in R):.2f}")
        print(f"  win steps  mean {st.mean(steps):.1f} a round (p90 {q(steps,.9)}), {st.mean(steps)/st.mean(spins):.2f} a spin   spins that pay nothing {100*sum(x==0 for x in sp)/len(sp):.0f}%")
        if stp:
            print(f"  one step   median {100*st.median(stp):.2f}% of cost; {100*sum(x<.01 for x in stp)/len(stp):.0f}% of steps pay under 1% of cost and carry {100*sum(x for x in stp if x<.01)/sum(stp):.0f}% of the return")
        print("  chains by  " + "   ".join(f"{k}: {100*sum(r[7][k] for r in R)/max(1,sum(steps)):.0f}% of steps, {100*sum(r[6][k] for r in R)/tot:.0f}% of return" for k in ("drop", "strike", "undertow")))
        print(f"  helps      {st.mean(r[3] for r in R):.1f} strikes, {st.mean(r[4] for r in R):.2f} undertows a round")


if __name__ == "__main__":
    main()
