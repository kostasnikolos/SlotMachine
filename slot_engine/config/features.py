"""Feature switches and their tuning (docs/feature_ideas_brief.md, "the pressure package").

Every number here moves the math: change it, run `python scripts/math_check.py --full`, re-pin the baseline with
`--write-pin artifacts/math_baseline.json` in the same commit and update docs/math_calibration.md.
"""

# A. Crush depth (the Tombstone RIP "xRIP" idea in our fiction): in the base game, a round that never leaves the Sunlight
# Zone and returns less than CRUSH_THRESHOLD_X x the stake is crushed by pressure: it pays nothing and the front end shows
# the symbols imploding instead of a dust win. Measured 2026-11-06 on the calibrated engine: 44% of base rounds pay
# < 0.1x the stake; at 0.01x the crush voids 19% of rounds, hit frequency 49% -> ~31%, RTP sink < 0.1 pt. 0.015x -> 24%.
CRUSH_DEPTH_ENABLED: bool = True
CRUSH_THRESHOLD_X: float = 0.01       # fraction of the round's stake below which a Level-0 return is crushed

# B. Pressure multiplier, bounded by the fiction: the multiplier IS the depth. Inside a descent every win is multiplied by
# 1 + PRESSURE_PER_LEVEL x (levels descended in this round), capped. A bought bonus starts at its entry level with 1x and
# builds as it descends further. At the Core the fixed Ultra 2x and the pressure multiplier do not stack: the larger applies.
# (A first draft that added +1 per winning cascade sent every descent to the 15,000x cap: deep cascades chain 20+ steps.)
# Switched on 2026-11-06 with the "pressure package" recalibration (docs/math_calibration.md): on the pre-package weights
# +0.5/level alone sent the base to 239% and Standard to 105%, so the natural descent was made rarer (L3 threshold 24 -> 32,
# L4 100 -> 126, L5 200 -> 285) and the Level-0 table was moved from highs to mids (fewer pressure points per win).
PRESSURE_MULT_ENABLED: bool = True
PRESSURE_PER_LEVEL: float = 0.5        # base game: L1 1.5x, L2 2x, L3 2.5x, L4 3x, L5 3.5x; Standard buy: L4 1.5x (L5 = the Core's 2x)
PRESSURE_CAP: float = 4.0

# C. Second breath: a Leviathan bite during free spins has a chance to award extra spins, capped per round.
# (A retrigger on every bite never ends a bonus: the creature is re-armed every spin at depth.)
# Switched on 2026-11-06 with the same recalibration. The Ultra is the mode that fixes these numbers: it starts at the Core, so
# only the retrigger touches it, and at 15% / cap 3 the 8-spin round averages 9.3 spins (+16%); the Level-5 table absorbs
# that (wild 1% -> 0, sediment 3% -> 4%). 20% / cap 4 (+24%) needs sediment at the 5% ceiling and is kept as the dial's end.
BITE_RETRIGGER_ENABLED: bool = True
BITE_RETRIGGER_CHANCE: float = 0.15
BITE_RETRIGGER_SPINS: int = 1
BITE_RETRIGGER_MAX_PER_ROUND: int = 3

# D. The Lure (the roadmap's "bioluminescent bloom"): at the start of a spin the Leviathan's lure may come down behind the
# reels and light a few cells on the first three reels (every way has to cross them). A lit cell carries a multiplier; when
# a win runs through lit cells, that step's payout is multiplied by the SUM of the lit cells it used, and those lights go
# out. Lights that were not used stay on their cells through the spin's cascades and die with the spin.
# It multiplies what the spin already pays, so it is an RTP source in every mode: its share is measured by the gate and
# taken back out of the paytable (docs/math_calibration.md, "The Lure").
LURE_ENABLED: bool = True
LURE_CHANCE_BASE: float = 0.026         # per paid spin: about once in 30
LURE_CHANCE_FREE: float = 0.130         # per free spin above the Core
LURE_CHANCE_CORE: float = 0.100         # per free spin at the Core (six reels dilute it, so it comes more often)
LURE_CHANCE_BASE_FREE: float = 0.095    # free spins won in the base game (its descents): between the paid and the bought chance
LURE_KEEP_IN_FREE_SPINS: bool = True     # an unused light stays lit through the rest of a free-spin round
LURE_CELL_CAP: int = 10                 # a cell lit twice adds up, to this much
LURE_REELS: int = 3                     # lights land on reels 1..LURE_REELS
LURE_COUNT_WEIGHTS = {1: 45, 2: 40, 3: 15}
LURE_MULT_WEIGHTS = {2: 75, 3: 20, 5: 5}
# On a paid spin the lure is as frequent but gentler (fewer lights, no x5): a 6M-round reading put the base game at
# 99.4% with the tables above on every spin (and 98.4% before the Lure existed: see docs/math_calibration.md).
LURE_BASE_COUNT_WEIGHTS = {1: 85, 2: 15}
LURE_BASE_MULT_WEIGHTS = {2: 90, 3: 10}

# E. The Feeding, v2 "the Hunger" (owner 2026-12-19, second pass: "better a mechanism that wins the next spin, like the
# descent to the last level, or wins a bigger wild, like Beheaded's Tzantza spins; a chance of a wild as big as the
# whole screen; as it is it looks like a multiplier that only ticks up").
# At the Core the Leviathan is on the board every free spin: a wild block that jumps to a new place each spin and holds
# through that spin's cascades (a cell that paid is spent for the spin; the block counts as ONE wild per reel). Every
# HIGH predator under it when it lands is eaten. Eaten predators fill its hunger; each threshold is a LEVEL: the block
# grows, its multiplier steps up, and +2 free spins are banked. The last level is the SURFACING: the next spin the whole
# board is the creature (every cell wild, counted as normal ways), and the round ends on that spin. A Lure light under
# it is swallowed: its value adds to the multiplier for the rest of the round.
FEEDING_ENABLED: bool = True
FEEDING_SIZES = [(2, 2), (3, 3), (4, 4)]       # (rows, cols) per level; the level after the last is the surfacing
FEEDING_LEVEL_MULT = [3, 6, 10]                # the block's multiplier at each level
FEEDING_SURFACE_MULT: int = 10                 # ...and on the surfacing spin (in practice the round's max-win cap)
FEEDING_GROW_AT = [7, 24, 80]                 # predators eaten (round total) to reach level 1, level 2 and the surfacing
FEEDING_GROW_SPINS: int = 2                    # banked per level reached (the surfacing banks exactly one spin: itself)
FEEDING_MULT_STEP: int = 1                     # added per jump on top of the level's multiplier
FEEDING_MULT_CAP: int = 20
FEEDING_FIRST_REEL: int = 1                    # 0-based: the block never covers reel 1, so a win still needs a symbol there
FEEDING_CORE_BASE_MULT: int = 0                # 0 = ways that miss the creature keep the Core's fixed 2x
FEEDING_FINALE_SCARS: int = 0                  # v1's last-spin scars: off in v2 (the surfacing is the finale)
