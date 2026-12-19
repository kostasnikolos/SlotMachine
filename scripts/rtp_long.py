"""rtp_long.py - a long, separate-seed measurement of the two noisy modes (base, xBet), which the gate's sample cannot
pin down (their standard error is 2-3 points there). Not a gate: a reading.
    python scripts/rtp_long.py            # 6M base rounds, 2.4M xBet rounds, ~2 min on 10 cores"""
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import math_check as M  # noqa: E402

if __name__ == "__main__":
    k = int(sys.argv[1]) if len(sys.argv) > 1 else 1          # python scripts/rtp_long.py 4 -> 24M base, 9.6M xBet
    jobs = [("NONE", s, 250_000) for s in range(301, 301 + 24 * k)] + [("XBET_SONAR_2X", s, 100_000) for s in range(601, 601 + 24 * k)]
    with Pool(10) as p:
        res = p.map(M._worker, jobs)
    for mode in ("NONE", "XBET_SONAR_2X"):
        r = [x[2] for x in res if x[0] == mode]
        bet = sum(x["total_bet"] for x in r); pay = sum(x["total_payout"] for x in r); per = [x["measured_rtp"] for x in r]
        n = sum(x["spins_run"] for x in r)
        print(f"{mode:<14} rounds {n:>9,}  RTP {100 * pay / bet:6.2f}%  +/-{st.stdev(per) / len(per) ** 0.5:.2f} (SE)  "
              f"hit {sum(x['hit_frequency'] * x['spins_run'] for x in r) / n:.2f}%")
