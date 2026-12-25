# Math calibration — The Descent

Scope: `slot_engine/config/weights.py`, `slot_engine/config/symbols.py` (paytable, depth thresholds,
natural free-spin awards), `slot_engine/config/rtp_profiles.py`, `slot_engine/simulation/monte_carlo.py`,
`scripts/math_check.py`. No engine logic (`state_machine.py`, `ways_evaluator.py`, `grid.py`, `creature.py`,
`vents.py`) and nothing under `slot_engine/static/` was changed.

## The problem

As the depth levels purged low symbols, the old weight tables filled the freed probability mass with
`DEAD_SEDIMENT` blockers: 110 / 150 / 200 weight at Levels 3 / 4 / 5, i.e. 48% of the cells in a Standard
Bonus and 67% of the cells in the Ultra Bonus were empty sediment. The owner's rule is that a purged low's
seat goes to a *higher-paying symbol*, with sediment at most a rare blocker (<= 5% of cells at any level).

The old model was also uncalibrated: base game 57% RTP at 77% hit frequency with a 36x max win and
no natural descent (Level 1 reached on 0.1% of spins, Level 3 never), Standard Bonus 117% of its 100x price,
Ultra Bonus 40% of its 350x price.

## Targets and assumptions

* Target RTP 96.05% (`rtp_profiles.py`, profile `default`).
* **Assumption (industry norm): every feature buy returns the same 96.05%, measured against its own price**:
  xBet 2x, Standard 100x, Ultra 350x, Mystery 200x (60% Standard / 40% Ultra, so 0.6*100 + 0.4*350 = 200;
  Mystery is therefore automatically on target when Standard and Ultra are). This is now recorded as
  `FEATURE_BUY_COSTS` / `feature_rtp_target()` in `rtp_profiles.py`.
* Max win cap 15,000x bet, unchanged.
* High volatility: most buys return well under their price, the top of the distribution is rare and large.

## Results: before / after

Measured with `scripts/math_check.py --full` (gate seeds 11-88: 800k base rounds, 160k xBet, 24k Standard,
20k Ultra, 20k Mystery) pooled with the calibration harness on independent seeds 1-16 (800k base, 320k xBet).
RTP is expressed as % of the mode's own cost; the +/- is one standard error of the pooled estimate.

| Mode | Cost | RTP before | RTP after | Hit freq after | Max win after (x bet) | Sediment share before | after |
|---|---|---|---|---|---|---|---|
| Base game (NONE) | 1x | 57.2% | **97.4%** (±1.0; gate 98.2, harness 96.6) | 30.7% (49.4% before crush depth) | ~3,400x | 0% | 0% at L0, 0.5% of all base cells |
| XBET_SONAR_2X | 2x | 85.6% | **94.8%** (±1.5; gate 92.6, harness 95.9) | 76.3% | ~2,900x | 0.04% | 1.9% |
| STANDARD_BONUS_100X | 100x | 114.7% | **95.8%** (±1.1) | 100% | ~4,200x (42x cost) | 47.8% | 2.1% |
| ULTRA_BONUS_350X | 350x | 36.6% | **95.2%** (±0.5) | 100% | 15,000x cap (1 in 20k rounds) | 67.3% | 3.0% |
| MYSTERY_BUY_200X | 200x | 61.5% | **96.6%** (±0.7) | 100% | ~4,900x | 56.3% | 2.5% |

"Before" figures come from the original `monte_carlo.py` runs of the same seeds (3 x 15k base, 3 x 6k xBet,
3 x 1.2k per bonus). The latest full-gate table is kept in `artifacts/math_gate_full.txt` /
`artifacts/math_gate_full.json`.

Depth reach per round after calibration:

| Mode | L0 | L1 | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|---|
| Base | 95.3% | 1.8% | 0.9% | 1.67% | 0.32% | 0.04% |
| xBet | — | 90.3% | 4.6% | 4.7% | 0.35% | 0.04% |
| Standard buy | — | — | — | 41% | 47% | 12% |
| Ultra buy | — | — | — | — | — | 100% |

Where the base RTP comes from: flat Level-0 pays ~1.5 pts, Level 1-2 descents ~0.5 pts, natural Level 3-4
rounds ~79 pts, natural Level 5 rounds ~15 pts. The base game is feature-driven: 61% of spins lose,
37% pay under 1x, 1.9% of spins (the descents) carry the RTP, and the largest observed base wins are
2,000-3,200x. The `default` profile budgets in `rtp_profiles.py` were updated to this measured split.

## Final weights per level (pre-package; superseded 2026-11-06, see "Pressure package calibration" below)

Weights are relative integers; compare shares within a level. `DEAD_SEDIMENT` share of *generated cells*
is measured by the gate (L1 2.0%, L2 2.0%, L3 2.1%, L4 2.2%, L5 3.5% max; limit 5%).

| Symbol | L0 (x32 scale) | L1 (x8 scale) | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|---|
| LOW_10 | 384 | 0 | 0 | 0 | 0 | 0 |
| LOW_J | 384 | 112 | 0 | 0 | 0 | 0 |
| LOW_Q | 384 | 104 | 16 | 0 | 0 | 0 |
| LOW_K | 384 | 104 | 15 | 11 | 0 | 0 |
| LOW_A | 384 | 96 | 14 | 11 | 13 | 0 |
| MID_HELMET | 320 | 112 | 16 | 12 | 14 | 21 |
| MID_COMPASS | 320 | 104 | 15 | 12 | 14 | 19 |
| HIGH_VIPER | 288 | 64 | 9 | 13 | 15 | 17 |
| HIGH_ANGLER | 256 | 56 | 8 | 13 | 14 | 16 |
| HIGH_SQUID | 160 | 40 | 6 | 12 | 13 | 14 |
| HIGH_LEVIATHAN | 96 | 24 | 3 | 10 | 12 | 10 |
| WILD_MAW | 67 | 9 | 2 | 4 | 5 | 1 |
| DEAD_SEDIMENT | 0 | 16 | 2 | 2 | 2 | 3 |
| *sediment share* | 0% | 1.9% | 1.9% | 2.0% | 2.0% | 3.0% |

Share by class: L0 lows 56% / mids 19% / highs+apex 23% / wild 2.0%; L5 mids 40% / highs 47% / apex 10% /
wild 1% / sediment 3%.

### Paytable (x bet per way)

| Symbol | 3 | 4 | 5 | 6 |
|---|---|---|---|---|
| HIGH_LEVIATHAN | 0.0135 | 0.0405 | 0.135 | 0.27 |
| HIGH_SQUID | 0.0081 | 0.0216 | 0.0675 | 0.135 |
| HIGH_ANGLER | 0.0054 | 0.0135 | 0.0405 | 0.081 |
| HIGH_VIPER | 0.00405 | 0.0108 | 0.027 | 0.054 |
| MID_COMPASS | 0.00216 | 0.0054 | 0.0135 | 0.027 |
| MID_HELMET | 0.00162 | 0.00405 | 0.0108 | 0.0216 |
| LOW_A | — | 0.0027 | 0.0081 | 0.0162 |
| LOW_K | — | 0.00216 | 0.00675 | 0.0135 |
| LOW_Q | — | 0.00162 | 0.0054 | 0.0108 |
| LOW_J | — | 0.00135 | 0.00405 | 0.0081 |
| LOW_10 | — | 0.00108 | 0.00324 | 0.00675 |

Depth thresholds (pressure points): L1 6, L2 13, L3 24, L4 100, L5 200 (were 15 / 35 / 65 / 160 / 260).
Natural free spins on level-up: L1 +2, L2 +2 (were +1 each), L3 +2, L4 +2, L5 +4 (unchanged).
Vent multiplier odds, pearl odds, bought-bonus spin counts (6 / 8) and the 15,000x cap are unchanged.

## What changed and why

1. **Sediment removed as filler (the owner's rule).** Every level's table is now a distribution over the
   *surviving paying symbols*; sediment is 0 at Level 0 and 2-3% at depth, where it still reads as the
   "silt that adjacent wins blow away" without acting as a brake on the math.

2. **Near-flat spreads at depth, not a steep pyramid.** On a 5-row ways grid a symbol with 30% weight is
   present in a reel 83% of the time, so a mid-heavy Level 5 never stalls: every refill wins again and
   every Ultra round runs into the 15,000x cap (measured: 73% of rounds capped). The cascade only stalls
   when each symbol is individually rare per reel, which means spreading the mass evenly over the 6-8
   survivors. The pyramid is kept gently (mids >= highs >= apex, wild small) and the *paytable* carries the
   value difference between symbols.

3. **Paytable rescaled (x0.027 of the old shape, lows pay from 4 reels).** The Ultra round (6 reels,
   7,776 ways, 2x global multiplier, 2x2 Leviathan wild each spin, vents on 3 reels) is the strongest
   state the engine can be in; its EV per spin fixes the paytable scale for the whole game. Removing the
   3-of-a-kind pay from the five low runes is what holds the base hit rate under 50% (3-reel low pays give
   ~77% on 5 rows).

4. **Depth thresholds lowered and L1/L2 descents give 2 spins.** This is the one lever outside the
   "weights, then paytable" order and it is flagged deliberately. With the Ultra fixing the paytable
   scale, a flat Level-0 spin is worth ~1.5% RTP; no weight table gets the base game to 96% without wilds so
   dense that every spin pays. The only honest source of base RTP is the designed mechanic itself, the
   natural descent, which the old thresholds (15 points when a winning combo earns 1-3) made unreachable.
   With 6 / 13 / 24 / 100 / 200 the base game descends to Level 3+ on 2.0% of spins and to the Ultra
   on 0.05%; a bought Standard Bonus climbs to Level 4 ~48% and ascends to Level 5 ~12% of the time, which
   is also what gives the Standard buy its top end. Thresholds are served by `/api/slot/paytable`, so the
   depth gauge in the front end follows automatically.

5. **xBet balanced against the base.** xBet (start at Level 1 with the Lurker armed) is extremely
   sensitive to the Level 1 wild share and to the L1->L2 gap (1.5 units -> 112%, 1.25 -> ~100%,
   1.125 -> ~95%); it is set to 1.125 wild units at Level 1 so that it returns ~2x the base EV for 2x the price.

6. **Tooling.** `monte_carlo.py` now prints ASCII only (UTF-8 reconfigured), takes `--seed`, emits `--json`,
   and reports sediment share per level, free spins per round and the per-round standard deviation.
   `scripts/math_check.py` is the gate.

## The gate

```
set PYTHONIOENCODING=utf-8                  (Git Bash: export PYTHONIOENCODING=utf-8)
python scripts/math_check.py                fast, ~20 s: 200k base, 40k xBet, 5k per bonus buy, seeds 11..88
python scripts/math_check.py --full         ~90 s: 800k base, 160k xBet, 24k/20k/20k bonus buys
python scripts/math_check.py --api http://127.0.0.1:8080
                                            live: checks the server runs this config, buys one ULTRA round,
                                            counts every dealt cell, fails if DEAD_SEDIMENT > 5%
```

Exit code 1 when a mode is outside +/-2 pts of 96.05% (window widened by 2 standard errors of the per-seed
spread, both printed, so the gate is deterministic without being flaky on the feature-driven modes), when
sediment exceeds 5% of generated cells at any level, or when a round exceeds the cap. Run it after every
change to `slot_engine/config/*` or `slot_engine/core/*`.

### Crush depth (2026-11-06): base hit frequency 49% → 30.7%

`slot_engine/config/features.py` `CRUSH_DEPTH_ENABLED` / `CRUSH_THRESHOLD_X = 0.01`: a base-game round that never leaves the
Sunlight Zone and returns less than 1% of its stake is crushed (`PRESSURE_CRUSH` event, payout 0). Measurement that
justified it: 44% of base rounds paid under 0.1× the stake (dust from the ×0.027 paytable scale), so the 49% "hit rate" was
mostly cents. At 0.01× the crush voids 19% of rounds; full gate after: base 98.09% (unchanged to the decimal: the crushed
cash is < 0.1 pt), hit 30.66%, every buy unchanged. The dial: 0.015× → 24%, 0.02× → 20%.

The pressure multiplier (B) and the bite retrigger (C) are implemented behind flags in the same file and **switched off**:
measured on the current weights, B at +0.5×/level sends the base to 239% and Standard to 105%; C at a 20% chance (cap 4)
sends the base to 279% and Ultra to 116%; even B 0.25/level cap 2 with C 5% cap 2 gives base 196%. The cause is structural:
~80% of the base RTP sits in the 2% of rounds that descend to Level 3+, so anything that scales deep rounds scales the RTP.
Turning them on needs the descent frequency rebalanced (thresholds up, deep weights down) and a full re-pin: done below.

### The pinned baseline (added 2026-11-06)

`artifacts/math_baseline.json` holds every mode's RTP, hit frequency and max win from the fast gate (fixed seeds 11–88).
Because the seeds are fixed, an unchanged engine reproduces those numbers to the third decimal; any drift above 0.05 pts
means the math changed. Two automatic runs: the GitHub Actions job `.github/workflows/math-gate.yml` on every push or
pull request that touches `slot_engine/config`, `slot_engine/core`, `slot_engine/simulation` or the gate; and the local
pre-commit hook `.githooks/pre-commit` (enable once per clone with `git config core.hooksPath .githooks`). A deliberate
recalibration re-pins in the same commit: `python scripts/math_check.py --write-pin artifacts/math_baseline.json`, and
this document's results table is updated.

## Trade-offs and remaining risks

* **Base hit frequency is 49%, not the 25-32% aspiration.** It is a property of the grid, not of the
  weights: with 11 symbols on 5 rows the chance that *some* symbol lands on reels 1-3 is ~45% even with
  perfectly flat weights and no 3-reel low pays. Getting to ~30% needs either 3-4 rows, 15+ symbols, or
  blockers at Level 0 (which the owner's rule forbids). What the calibration does instead is make those
  hits almost all sub-1x (37% of spins) so they read as "the reels moved", while the real wins are the
  descents. If 49% is unacceptable the clean fix is a row/symbol change in the engine, not a weight change.
* **Base and xBet are high-variance (std dev ~13x and ~9x per round).** 200k spins measure them to
  +/-3 pts, 800k to +/-1.5 pts; the fast gate can show a +/-3 pt swing between seed sets that is noise, not
  drift (the gate seeds read base 98.2 / xBet 92.6, the harness seeds 96.6 / 95.9 on the same config).
  Use `--full` before signing off a config, and treat the pooled numbers (97.4 / 94.8) as the best estimate:
  both are within ~1 SE of 96.05, i.e. the model is on target to the resolution a 1M-spin simulation has.
* **Bonus top end is modest.** Standard buys return <= 1x their price 73% of the time and 1-5x 25%;
  >5x (500x bet) is ~0.03%, and the Ultra reaches the cap only ~1 in 20,000 rounds. The engine has no
  retrigger, sticky-multiplier or progressive mechanic inside a bonus, so the long tail comes only from
  the Maelstrom / vent compounding and from ascension. Adding one of those would be the next step for a
  "rare 500x+" feel inside buys.
* **Weights at L0 / L1 use x32 / x8 integer scales** because the wild share has to be tuned in
  fractions of a unit (2.09 and 1.125). Doubling `WILD_MAW` at Level 0 from 2 to 3 units moves the base RTP
  from ~92% to ~168%, so treat that cell as the most dangerous number in the config.
* **Only the `default` profile is calibrated.** `regulatory_94` and `promo_966` carry targets but share
  the same weights/paytable; they need their own paytable scale (roughly x0.98 and x1.006) before use.
* **Pearl ascension** is left at 0.1% per cell and contributes negligibly; it is a tunable reserve.
* The thresholds and +2 spins at L1/L2 change how often the front end plays level-up choreography in the
  base game (Level 1 on 1.7% of spins instead of 0.1%). This was verified only in simulation, not visually.


## Pressure package calibration (2026-11-06): B and C switched on

`features.py`: **B** `PRESSURE_MULT_ENABLED`, +0.5x per level descended in the round, cap 4x (base game: L1 1.5x, L2 2x,
L3 2.5x, L4 3x, L5 3.5x; Standard buy: L4 1.5x, L5 = the Core's own 2x; Ultra: nothing). **C** `BITE_RETRIGGER_ENABLED`,
every Leviathan bite during free spins has a 15% chance of +1 spin, at most 3 per round. Crush depth (A) stays on at 0.01x.

### Why the package had to be paid for elsewhere

Both features scale the deep rounds, and the deep rounds *are* the base RTP. On the pre-package config B alone put the
base at 239%, C alone at 279% (the extra spins converted into Level 4-5 reach: natural Core rounds went 0.04% -> 0.44%),
both together at 634%. C alone also lifted the Ultra to 116%: an 8-spin round averages 9.9 spins at 20% / cap 4.

Levers used, in the order of the calibration notes: depth thresholds (base and xBet descent frequency, Standard's climb),
the Level-0 table (base-only: the base game's L0 wild share and its high/mid split), the Level-5 table (Ultra-only).
Paytable, bought spin counts (6 / 8) and the natural free-spin awards per level are untouched.

The couplings that shaped the search:

* **Base and xBet share the L3 threshold.** xBet starts cold at Level 1 (one spin, no banked spins); all of its value
  is the 2-5% of rounds that reach Level 3, and that is set by the L1->L3 gap. L3 at 40 drops xBet to 39%; L3 at 32
  keeps it on target. The base game then needs its own lever, and the Level-0 table is the only one xBet never sees.
* **The L0 wild sets the base hit rate as well as the RTP.** 2.09 -> 1.5 units alone brings the base to ~105% but the hit
  rate to 27.4% (under the 28% floor). Moving Level-0 mass from highs to mids fixes that: mids pay from 3 reels like the
  highs (hits kept), but earn 1 pressure point instead of 2-3 (fewer descents). Each step of 32 units off every high
  (-128 total) onto the two mids adds ~1.7 pts of hit rate and takes ~20 pts of RTP at a given wild share.
* **The Ultra fixes C.** It starts at the Core, so B adds nothing and only C touches it; it had to come down ~13 pts.
  Shifting the L5 table towards mids makes cascades *longer* (more concentrated), not shorter; the levers that work are
  the table wild (1% -> 0: -11 pts) and sediment (3% -> 4%: ~-3.5 pts; 5% would sit on the ceiling).

### Attempts (fast gate, seeds 11-88, RTP as % of each mode's cost; base/xBet carry +/-3-5 pts of seed noise)

Thresholds are L3 / L4 / L5 unless L1 / L2 are listed (6 / 13 throughout). L0 wild in x32 units; "S2" = Level-0 highs
-48 each (Viper 288->240, Angler 256->208, Squid 160->112, Leviathan 96->48) and mids +96 each (320->416). Blank cells:
mode not run in that trial (the runner can run one mode at a time; Ultra depends only on C and the L5 table, Standard on
the L4/L5 gaps and C).

| # | B | C | thresholds | L0 | L5 | base | xBet | Standard | Ultra | Mystery | base hit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | off | off | 24/100/200 | wild 67 | wild 1, sed 3 | 97.4 | 95.4 | 95.8 | 94.3 | 98.6 | 30.8 |
| 1 | 0.5/cap 4 | off | 24/100/200 | | | 239 | 187 | 105 | 94.3 | 101 | 30.8 |
| 2 | off | 20%/1/cap 4 | 24/100/200 | | | 279 | 222 | 189 | 116 | 144 | 30.7 |
| 3 | 0.5/4 | 20%/1/4 | 24/100/200 | | | 634 | 424 | 203 | 116 | 149 | 30.7 |
| 4 | 0.5/4 | 20%/1/4 | 40/160/320 | | | 94.6 | 39 | 89 | 116 | 110 | 30.6 |
| 5 | 0.5/4 | 20%/1/4 | 50/200/400 | | | 28.6 | 12 | 79 | 116 | 106 | 30.7 |
| 6 | 0.5/4 | 20%/1/4 | 8/18/50/200/400 | | | 13.9 | 5.7 | 79 | 116 | 106 | 30.7 |
| 7 | 0.5/4 | 20%/1/4 | 10/24/60/240/480 | | | 3.0 | 2.1 | 76 | 116 | 105 | 30.6 |
| 8 | | 15%/1/3 | | | as was | | | | 109.4 | | |
| 9 | | 15%/1/3 | | | sed 5 | | | | 102.2 | | |
| 10 | | 15%/1/3 | | | wild 0 | | | | 98.4 | | |
| 11 | | 15%/1/3 | | | mids 24/22, highs 16/14/12/8 | | | | 104.6 | | |
| 12 | | 15%/1/3 | | | mids 27/25, highs 15/13/11/7 | | | | 110.7 | | |
| 13 | | 15%/1/3 | | | **wild 0, sed 4** | | | | **94.9** | | |
| 14 | | 15%/1/3 | | | x2 scale, wild 1 (0.5%), sed 7 | | | | 103.5 | | |
| 15 | | 20%/1/4 | | | wild 0, sed 5 (4.9%) | | | | 95.0 | | |
| 16 | | 20%/1/3 | | | wild 0, sed 4 | | | | 98.9 | | |
| 17 | 0.5/4 | 15%/1/3 | 30/160/320 | wild 67 | wild 0, sed 4 | 196 | 114 | 75 | 94.9 | 90 | 30.7 |
| 18 | 0.5/4 | 15%/1/3 | 32/160/320 | wild 67 | wild 0, sed 4 | 173 | 93 | 77 | 94.9 | 93 | 30.7 |
| 19 | 0.5/4 | 15%/1/3 | 30/200/400 | wild 67 | wild 0, sed 4 | 195 | 115 | 71 | 94.9 | 88 | 30.7 |
| 20 | 0.5/4 | 15%/1/3 | 32/140/300 | wild 67 | wild 0, sed 4 | 177 | 93 | 87 | 94.9 | 92 | 30.7 |
| 21 | 0.5/4 | 15%/1/3 | 32/140/300 | wild 48 | wild 0, sed 4 | 105 | | | | | 27.4 |
| 22 | 0.5/4 | 15%/1/3 | 32/140/300 | wild 40 | wild 0, sed 4 | 87 | | | | | 25.9 |
| 23 | 0.5/4 | 15%/1/3 | 32/140/300 | wild 32 | wild 0, sed 4 | 55 | | | | | 24.3 |
| 24 | 0.5/4 | 15%/1/3 | 32/130/280 | | wild 0, sed 4 | | | 93.3 | | | |
| 25 | 0.5/4 | 15%/1/3 | 32/120/260 | | wild 0, sed 4 | | | 108.6 | | | |
| 26 | 0.5/4 | 15%/1/3 | 32/130/300 | | wild 0, sed 4 | | | 92.0 | | | |
| 27 | 0.5/4 | 15%/1/3 | 32/120/300 | | wild 0, sed 4 | | | 99.0 | | | |
| 28 | 0.5/4 | 15%/1/3 | 32/125/290 | | wild 0, sed 4 | | | 97.8 | | | |
| 29 | 0.5/4 | 15%/1/3 | 32/128/280 | | wild 0, sed 4 | | | 94.4 | | | |
| 30 | 0.5/4 | 15%/1/3 | 32/126/285 | | wild 0, sed 4 | | | 95.4 | | | |
| 31 | 0.5/4 | 15%/1/3 | 32/128/280 | wild 67, highs -32 / mids +64 | wild 0, sed 4 | 161 | | | | | 32.6 |
| 32 | 0.5/4 | 15%/1/3 | 32/128/280 | wild 56, highs -32 / mids +64 | wild 0, sed 4 | 118 | | | | | 30.5 |
| 33 | 0.5/4 | 15%/1/3 | 32/128/280 | wild 56 | wild 0, sed 4 | 137 | | | | | 28.8 |
| 34 | 0.5/4 | 15%/1/3 | 32/128/280 | wild 60, S2 | wild 0, sed 4 | 134 | | | | | 33.0 |
| 35 | 0.5/4 | 15%/1/3 | 32/126/285 | wild 52, S2 | wild 0, sed 4 | 107 | | | | | 31.8 |
| 36 | 0.5/4 | 15%/1/3 | 32/126/285 | wild 52, highs -64 / mids +128 | wild 0, sed 4 | 108.5 | | | | | 34.0 |
| 37 | 0.5/4 | 15%/1/3 | 32/126/285 | wild 56, highs -64 / mids +128 | wild 0, sed 4 | 128 | | | | | 34.6 |
| **38** | **0.5/4** | **15%/1/3** | **32/126/285** | **wild 48, S2** | **wild 0, sed 4** | **97.0** | **99.0** | **95.4** | **94.9** | **99.3** | **31.1** |

### Result (row 38), full gate (`--full`: 800k base, 160k xBet, 24k / 20k / 20k buys; `artifacts/math_gate_full.txt`)

| Mode | Cost | RTP (% of cost) | delta | +/-SE | Hit % | Max win | Caps | Sediment | Levels reached |
|---|---|---|---|---|---|---|---|---|---|
| Base game | 1x | **97.50** | +1.45 | 2.18 | **31.07** | 4,627x | 0 | 0.35% | L1 0.91 / L2 1.06 / L3 0.76 / L4 0.08 / L5 0.00 |
| xBet | 2x | **98.11** | +2.06 | 2.56 | 76.2 | 1,572x cost (3,143x bet) | 0 | 1.9% | L2 7.4 / L3 2.3 / L4 0.14 / L5 0.00 |
| Standard 100x | 100x | **95.81** | -0.24 | 0.76 | 100 | 28x cost (2,820x bet) | 0 | 2.0% | L4 49.0 / L5 2.25 |
| Ultra 350x | 350x | **95.58** | -0.47 | 0.56 | 100 | 42.9x cost (15,000x cap, 1 in 20k) | 1 | 4.0% | L5 100 |
| Mystery 200x | 200x | **97.22** | +1.17 | 0.52 | 100 | 66x cost (13,200x bet) | 0 | 3.0% | L3 29 / L4 29 / L5 41 |

Fast gate (the pinned baseline, `artifacts/math_baseline.json`, written with `--write-pin` in the same commit):
base 96.96 / xBet 99.00 / Standard 95.41 / Ultra 94.92 / Mystery 99.33, base hit 31.14%.
xBet reads +2.06 on the full run and +2.95 on the fast one with a standard error of 2.6-5.9 pts; the fast trial on the
same thresholds with the old Level-0 table read 93, so the pooled estimate is ~96-97. The gate's pass window is
tolerance + 2 SE and both runs pass on every mode. The hook and CI run the fast gate with `--pin`, so the pin is a
fast-run pin; `--full --pin` reports a mode mismatch by design (compare the full table above instead).

Win buckets, % of rounds (x cost):

| Mode | loss | <1x | 1-5x | 5-20x | 20-100x | 100-500x | 500x+ |
|---|---|---|---|---|---|---|---|
| Base (before -> after) | 69.2 -> 68.9 | 28.7 -> 30.0 | 0.13 -> 0.21 | 0.71 -> 0.09 | 1.00 -> 0.46 | 0.18 -> 0.28 | 0.01 -> 0.02 |
| xBet | 40.8 | 56.8 | 0.19 | 0.91 | 1.18 | 0.17 | 0.01 |
| Standard | 0 | 67.3 | 32.0 | 0.76 | 0.00 | 0 | 0 |
| Ultra | 0 | 68.7 | 30.6 | 0.62 | 0.03 | 0 | 0 |
| Mystery | 0 | 68.7 | 29.9 | 1.29 | 0.07 | 0 | 0 |

What the package did to the shape: the base game's 5-100x band (the old L1-L3 descents) is a third of what it was
(1.7% -> 0.55% of rounds) and the 100x+ band rose 60% (0.19% -> 0.30%); the base max win on the gate seeds went
2,100x -> 4,600x. Descents are rarer and bigger: that is the point of B. In the buys, 500x bet is 5x the Standard's
cost: 0.76% of Standard rounds pay 5-20x cost (1.7% before the package, when a Standard reached the Core 12% of the time;
now 2%, with the Level-4 1.5x and the bites instead). The buys' top end is still modest: no Standard or Ultra round in
24k / 20k reached 100x cost, and the Ultra's cap hit stays 1 in 20k rounds. A larger buy top end needs a mechanic inside
the bonus (sticky multiplier, progressive), not more of B/C: both sit at their RTP ceiling here.

### Final thresholds and weights

Depth thresholds: L1 6, L2 13, **L3 32** (was 24), **L4 126** (was 100), **L5 285** (was 200). Natural free spins
unchanged (L1 +2, L2 +2, L3 +2, L4 +2, L5 +4). Bought spins unchanged (6 / 8). Paytable unchanged.

| Symbol | L0 (x32) | L1 (x8) | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|---|
| LOW_10 | 384 | 0 | 0 | 0 | 0 | 0 |
| LOW_J | 384 | 112 | 0 | 0 | 0 | 0 |
| LOW_Q | 384 | 104 | 16 | 0 | 0 | 0 |
| LOW_K | 384 | 104 | 15 | 11 | 0 | 0 |
| LOW_A | 384 | 96 | 14 | 11 | 13 | 0 |
| MID_HELMET | **416** (was 320) | 112 | 16 | 12 | 14 | 21 |
| MID_COMPASS | **416** (was 320) | 104 | 15 | 12 | 14 | 19 |
| HIGH_VIPER | **240** (was 288) | 64 | 9 | 13 | 15 | 17 |
| HIGH_ANGLER | **208** (was 256) | 56 | 8 | 13 | 14 | 16 |
| HIGH_SQUID | **112** (was 160) | 40 | 6 | 12 | 13 | 14 |
| HIGH_LEVIATHAN | **48** (was 96) | 24 | 3 | 10 | 12 | 10 |
| WILD_MAW | **48** (was 67) | 9 | 2 | 4 | 5 | **0** (was 1) |
| DEAD_SEDIMENT | 0 | 16 | 2 | 2 | 2 | **4** (was 3) |

Shares: L0 lows 56% / mids 24% / highs+apex 18% / wild 1.4%; L5 mids 40% / highs 47% / apex 10% / sediment 4%.
L1-L4 tables unchanged.

Sediment measured by the full gate: L1 2.0%, L2 1.9%, L3 2.1%, L4 2.2%, L5 4.0% in the Ultra. The gate prints an L5
maximum of 4.98%: that is the base game's few hundred Core rounds in one seed (a tiny sample); the Ultra itself is 3.97%.
It is deterministic on the gate seeds, so CI reproduces it, but it leaves no headroom: keep L5 sediment at 4 or lower.

### Trade-offs

* **The natural Core is gone from the base game** (L5 reach 0.04% -> ~0.00%: a handful of rounds in 800k) and the
  natural Level 4 is 4x rarer (0.33% -> 0.08%). The 2.5x pressure at Level 3 carries the base RTP instead. If the owner
  wants the Ultra to stay reachable from a paid spin, the dial is the L5 threshold (285 -> ~240 gives it back at the cost
  of ~5-8 pts of base RTP to be recovered from the L0 wild, ~4 units).
* **Fewer Standard ascensions** (Core reach 12% -> 2.25%): the Standard's value now comes from Level 4 (49% of rounds,
  1.5x pressure, xSplit) and the bites (8.3 spins per round instead of 7.7).
* **xBet has no lever of its own** (it starts at the L1 threshold with no banked spins; `progression.py`'s docstring
  says "+2 spins", the code gives 0). It is on target only because the L3 threshold was left at 32; any further base
  rebalance has to go through the Level-0 table, not the thresholds.
* **The Level-5 table has no wild.** The Leviathan's own 2x2 strike wild still lands every spin at the Core (the creature
  re-arms each spin), so the Ultra is not wild-less in play; but a table wild never drops at the Core now.
* `rtp_profiles.py` budgets (base 1.5 / lifeline 0.5 / Standard-depth 79 / Core 15 pts) are stale in their split: the
  Core's share of the base RTP is ~0 now and the Level-3/4 share ~95%. They are informational only (nothing reads them).

## The Lure (2026-12-19)

Feature D in `slot_engine/config/features.py`. At the start of a spin the lure may light 1-3 cells on reels 1-3 (count
45/40/15 %), each with x2 / x3 / x5 (75/20/5 %). A win that runs through lit cells has that cascade step multiplied by
the sum of the lit cells it used; used lights go out, unused ones last through the spin's cascades.

| Step | base | xBet | Standard | Ultra | Mystery | note |
| --- | --- | --- | --- | --- | --- | --- |
| before | 97.50 | 98.11 | 95.81 | 95.58 | 97.22 | pinned 2026-11-06 |
| first draft: 7% / 14%, 2-4 lights, up to x10 | 122.23 | 119.98 | 120.09 | 109.74 | 111.13 | far too hot |
| 4.2% / 8.9% / Core 16.5%, 1-3 lights, up to x5 | 105.51 | 96.88 | 102.47 | 104.41 | 103.45 | share about 7-9 % |
| paytable x0.93 | 98.12 | 90.10 | 95.30 | 97.10 | 96.21 | seeds 11..88 |
| same, seeds 101..108 | 99.73 | 99.13 | 95.87 | 98.51 | 97.49 | |
| same, seeds 201..208 | 97.49 | 95.26 | 96.26 | 96.94 | 98.27 | |
| **final: 4.0% / 8.9% / Core 14.0%** | **98.21** | **89.99** | **95.38** | **95.27** | **94.67** | seeds 11..88, gate PASS |

Reading it: the three bonus buys are measured tightly (SE 0.6-1.0) and sit inside the window. Base and xBet are
feature-driven and noisy (SE 2.2-2.6 at 800k / 160k rounds): xBet reads 90.0 on the gate's seeds and 99.1 / 95.3 on the
two other seed sets, so its true value is near the target but **not pinned down**; a longer xBet run (1M+ rounds) is the
open item. The Core gets its own, higher chance because six reels dilute a light on the first three.

Gate change made in the same pass: per-level DEAD_SEDIMENT share is now pooled over the seeds (sum of counts) instead of
the worst single seed. The Core's share read 5.07 % from the base game's few hundred Core cells per seed (4.98 % before
the RNG stream moved); pooled it is 3.99 %, which is what the weight table says. The 5 % ceiling is unchanged.

Baseline re-pinned (`artifacts/math_baseline.json`, FAST run); full table in `artifacts/math_gate_full.txt`.

## The Feeding: the Core bonus rebuilt (2026-12-19)

Owner: "the super bonus is a bit boring... not just 4 wilds on every hit... the adrenaline has to rise gradually."
Before: on every dead spin at the Core the same 2x2 wild at a random place, fixed 2x; 99% of Ultra rounds returned
under 5x their cost. Now (feature E in `slot_engine/config/features.py`, spec from the reference-slot review: Beheaded's
growing zone + San Quentin's jumping wilds): the creature is a wild block on the board every Core free spin. It jumps
each spin (+2 to its multiplier per jump, x2 -> x20), eats the HIGH predators it lands on, grows 2x2 -> 3 tall x 2 wide
-> 3x3 at 6 and 15 eaten (+1 spin each, replacing the 15% random retrigger at the Core), and on the last spin its four
most recent scars open as wilds. A way through the block is paid at the block's multiplier instead of the Core's 2x.

What the calibration needed, in order (Ultra RTP, % of its 350x cost):

| Step | Ultra | why |
| --- | --- | --- |
| block re-stamped after every tumble | 4264 | it paid on every tumble: 98.8% of rounds hit the 15,000x cap |
| a cell that paid is spent for the spin | 1016 | still a wall of wilds |
| block kept off reels 1-2 | 661 | |
| growth at 6 / 15 eaten, cap x8 | 411 | growth now lands on spins 3 and 7 (it was 2 and 4) |
| **the block counts as ONE position per reel** | 53 | a 3x3 wild multiplied the ways by 27; this is the rule that made it a slot again |
| block may reach reel 2, Core 2x kept for the other ways, cap x10 | 97 | passes, but the last spin carried 60% of the round |
| only 4 scars open, +2 per jump | 84-90 | last spin down to ~40%, middle spins carry more |
| **final: +2 per jump, cap x20** | **97.81** | full gate PASS |

Final full gate (seeds 11..88): base 99.05, xBet 94.29, Standard 97.42, Ultra 97.81, Mystery 96.65. Fast gate PASS and
re-pinned. Ultra rounds returning 5x cost or more: 0.65% before -> about 1% now; the shape of a round is in
`python scripts/ultra_probe.py`:

```
RTP 97.7%  median 0.73x cost  p90 1.72  p99 4.84  max 42.9   share under 1x 70%, over 5x 0.9%
spins mean 9.97   final size 2x2/3x2/3x3: [0, 3, 96] %   final multiplier mean 19.9
grows to 3x2 on spin (median) 3, to 3x3 on spin (median) 7
share of the round's return by spin: 1:2% 2:3% 3:4% 4:5% 5:5% 6:7% 7:8% 8:10% 9:13% 10:43%
```

Open items, honestly: (1) base reads 98-99 on every seed set tried today, about +2-3 over target and inside the gate's
noise window only because base is noisy; the Lure's base chance (3.4%) is the knob. (2) xBet is not pinned down
(90-100 across seed sets). (3) The last spin still carries ~40% of an Ultra round: a design choice (a finale), but if it
reads as "nothing until the end" in play, open fewer scars and raise the step. (4) The Standard buy now reaches a Core
that feeds, with only the spins it has left: check that a Core reached late does not feel short-changed.

### Later the same day: lights that stay, and the final pin

The reference review's note on the Lure ("spent on use, dies with the spin: nothing accumulates") was taken:
`LURE_KEEP_IN_FREE_SPINS` keeps an unused light lit through the rest of a free-spin round (a cell lit twice adds up,
cap x10), and at the Core a light under the creature is eaten on any spin, not only the spin it was lit on. That raised
every mode by 3-8 points, so the chances came down: base 3.0%, free spins 9.0%, Core 10.0%.

Final full gate (seeds 11..88): see `artifacts/math_gate_full.txt` (PASS); fast gate PASS and pinned. The rules are
held by `tests/test_features.py` (step payouts add up to the round; lights only on reels 1-3 and paid as their sum; the
creature jumps every Core spin, never shrinks, never loses multiplier, and the last jump is the only final one).

### The long reading (2026-12-19, evening) and what it changed

`python scripts/rtp_long.py` measures the two noisy modes on separate seeds: 6M base rounds, 2.4M xBet rounds.

| Version | base | xBet |
| --- | --- | --- |
| previous commit (a778d73, before the Lure and the Feeding) | 98.37 +/-0.93 | 97.40 +/-0.59 |
| today, Lure tables the same on every spin | 99.40 +/-0.69 | 98.58 +/-0.80 |
| today, gentler lights on paid spins (1-2 lights, x2/x3 only) | 98.72 +/-0.78 | 99.73 +/-0.93 |

Two things follow. First, base and xBet were already about 1.5-2.5 points over the 96.05 target before today: the gate's
800k / 160k rounds have a standard error of 2-3 points on these modes and could not see it. Second, even 6M rounds leave
+/-0.8, so the two modes cannot be tuned to the half-point with this tool; a 20M+ round reading (about 15 minutes a run)
is what would pin them.

Action taken: paid-spin lights made gentler (`LURE_BASE_*` in features.py), then the whole paytable x0.985 (x0.916 since
the morning). Final full gate (seeds 11..88): base 97.46, xBet 97.62, Standard 95.03, Ultra 95.20, Mystery 95.77, PASS;
fast gate PASS and pinned; base hit frequency 28.5%. Expected true values after the x0.985 step, from the table above:
base and xBet about 97-98, i.e. still roughly a point high. **Open: one 20M-round reading, then a last paytable step.**

## The Feeding v2, "the Hunger" (2026-12-19, night)

Owner, on v1: the creature's multiplier only ticked up ("it looks like Wild Potato / King Potato"); he wants levels that
WIN things, like the descent and like Beheaded's growing zone, and a chance of a wild as big as the whole screen.

v2 (`features.py` E): the creature still jumps every Core spin and eats the HIGH predators under it, but the eaten count
is a hunger meter with levels: 2x2 (x3) -> 3x3 (x6) at 7 eaten -> 4x4 (x10) at 24 -> the SURFACING at 80: one spin with
the whole board as the creature (every cell wild, counted as normal ways: in practice the round's 15,000x cap) and the
round ends there. Each level banks +2 free spins. +1 to the multiplier per jump on top of the level's (cap x20). A
bigger body eats more, so it accelerates toward the next level by itself. v1's last-spin scars are off.

| Setting (grow at / level x) | Ultra RTP | 4x4 reached | surfacing | n |
| --- | --- | --- | --- | --- |
| 5 / 14 / 40, x2 x3 x5 | 4254 | 99% | 99% | 6k (the big body eats ~9 a jump: far too fast) |
| 7 / 26 / 80, x3 x6 x10 | 90.6 | 88% | 1 in 1429 | 20k |
| **7 / 24 / 80, x3 x6 x10** | **95.6** | **93%** | **1 in 635 (7% of the return)** | 40k |

The surfacing threshold is steep (74 -> 0.7%, 80 -> 0.2%, 86 -> 0%): it is THE knob for the Ultra, each 0.1% of
surfacing is about 4 points of RTP. Round shape: levels on spins ~4 and ~8 of ~12; return per spin rises from 3% to 12%.

Then, for all modes together: paytable x0.98 (x0.898 since the morning) and `LURE_CHANCE_FREE` 0.09 -> 0.13 (gives the
Standard and Mystery buys back what the paytable step took). Full gate: base 99.21, xBet 95.18, Standard 96.68,
Ultra 96.48, Mystery 95.07, PASS; fast gate pinned. Base keeps reading 2-3 points high on the gate's seeds; the long
reading is the judge for it (see above).

### Closing the day (2026-12-19, late)

The free-spin Lure chance had leaked into the base game's own descents (they are free spins too), which is what kept
the base 2-3 points high. Bought bonuses now keep `LURE_CHANCE_FREE` / `LURE_CHANCE_CORE`; free spins won in the base
game use `LURE_CHANCE_BASE_FREE` (0.095). Cutting it to the paid-spin chance first took the base to 89.6: the base's
return lives in its descents, and the paytable cuts of the day had been paid back there by the Lure.

Final: long reading (12M base / 4.8M xBet, `python scripts/rtp_long.py 2`) **base 95.98 +/-0.54, xBet 94.73 +/-0.47**;
full gate base 95.45, xBet 94.41, Standard 96.68, Ultra 96.48, Mystery 95.07, PASS; fast gate pinned; tests 14 pass.
Open: xBet reads about 1.3 low on both measurements (inside the window); the knob is its own (the xBet weights), not the
Lure.

## Fewer hits, stronger wins (2026-12-25)

Owner: a bought bonus plays endlessly, with many spins and small wins; he suspected the helps, which keep adding wilds. The
profile confirmed it: 33 winning steps in a Standard round, half of them (and 87% of the return) in chains the help restarted, 74% under
1% of the price.

Changed: help on 40% of free spins instead of all; one multiplier wild in the Maelstrom instead of four; 4 reels to win at L3
and L4 and 6 at the Core; table wilds 4 -> 2 (L3) and 5 -> 3 (L4); Hunger +1 spin per level instead of +2, growing at 7 / 22 / 66;
depth thresholds 32 / 126 / 285 -> 26 / 52 / 100, since fewer hits earn fewer points; crush 0.01x -> 0.12x (pays are x9.4 there);
`DEPTH_PAY` new. The Undertow also runs in the server engine now (section F).

The base game lost 60 points on the way (20.7% at the first step), because its return came from the same endless chains
inside its descents. It came back through higher surface pays and descents that are 2.5 times as frequent.

Final full gate: base 95.04, xBet 90.97 (standard error 2.75), Standard 95.72, Ultra 96.37, Mystery 93.73, PASS. Independent
long reading: 95.10, 96.69, 94.67, 96.06, 96.59 (`RTP_MATH.md`). The fast gate is re-pinned.
