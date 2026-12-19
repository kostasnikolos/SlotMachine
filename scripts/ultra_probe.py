"""ultra_probe.py - how an Ultra (Core) round develops under the Feeding: return, length, levels, surfacing.
Not a gate (use scripts/math_check.py for that); a dial for tuning config/features.py E.
    python scripts/ultra_probe.py [rounds] [seed]"""
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slot_engine.config.symbols import FeatureBuyType  # noqa: E402
from slot_engine.core.rng import SlotRNG  # noqa: E402
from slot_engine.core.state_machine import SlotStateMachine  # noqa: E402

n = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
sm = SlotStateMachine(rng=SlotRNG(seed=int(sys.argv[2]) if len(sys.argv) > 2 else 5))
pays, spins, top, level_spin, by_spin, surf_pay = [], [], [], {}, {}, []
for _ in range(n):
    o = sm.execute_spin(1.0, feature_buy=FeatureBuyType.ULTRA_BONUS_350X)
    x = o.total_payout / o.bet
    pays.append(x)
    ev = [e if isinstance(e, dict) else e.__dict__ for e in o.events]
    jumps, k = [], 0
    for e in ev:
        if e["event_type"] == "MAW_JUMP":
            jumps.append(e["data"]); k = len(jumps)
        if e["event_type"] == "WIN_EVALUATION" and k:
            by_spin.setdefault(min(k, 12), []).append(e["data"]["step_payout"] / o.bet)
    spins.append(len(jumps))
    lv = max(j.get("next_level", j.get("level", 0)) for j in jumps)
    top.append(lv)
    if any(j.get("surfacing") for j in jumps):
        surf_pay.append(x)
    for i, j in enumerate(jumps):
        if j["grew"]:
            level_spin.setdefault(j.get("next_level", 0), []).append(i + 1)
pays.sort()
print("RTP %.1f%%  median %.2fx  p90 %.2f  p99 %.2f  max %.1f   under 1x %.0f%%  over 5x %.2f%%  over 20x %.2f%%" % (
    100 * st.mean(pays), st.median(pays), pays[int(n * .9)], pays[int(n * .99)], pays[-1],
    100 * sum(p < 1 for p in pays) / n, 100 * sum(p >= 5 for p in pays) / n, 100 * sum(p >= 20 for p in pays) / n))
print("spins mean %.2f  max %d   highest level reached: %s" % (st.mean(spins), max(spins),
      "  ".join("L%d %.1f%%" % (L, 100 * top.count(L) / n) for L in sorted(set(top)))))
print("level reached on spin (median): %s" % "  ".join("L%d %s" % (L, st.median(v)) for L, v in sorted(level_spin.items())))
if surf_pay:
    print("surfacing: 1 in %.0f rounds, mean return %.1fx cost, %.1f%% of all return" % (n / len(surf_pay), st.mean(surf_pay), 100 * sum(surf_pay) / sum(pays)))
tot = sum(sum(v) for v in by_spin.values())
print("share of return by spin:", " ".join("%d:%.0f%%" % (k, 100 * sum(v) / tot) for k, v in sorted(by_spin.items())))
