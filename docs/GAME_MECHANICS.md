# Game mechanics — The Descent: Abyssal Leviathan

Everything the server engine does, in the order a player meets it. Numbers are the live config on 2026-12-19
(`slot_engine/config/symbols.py`, `weights.py`, `features.py`; `slot_engine/core/*`). The RTP table at the end is the
measurement that closed the day. If a number here and the code disagree, the code is right: update this file.

## 1. The board

- 5 reels x 5 rows, **3,125 ways**, wins pay left to right on 3+ adjacent reels. At the Core: 6 x 5, **15,625 ways**.
- Symbols: five low runes (10 J Q K A), two mids (Helmet, Compass), four high predators (Viper, Angler, Squid,
  Leviathan), the Wild (the Maw), plus rare Pearls (bonus only) and Dead Sediment blockers (at most 5% of cells).
- **Cascades**: winning symbols are destroyed, the rest fall, new ones drop in, and the board is evaluated again until
  nothing pays. One spin can chain many wins.
- Max win: **15,000x the base bet** per round.

## 2. Progression: the descent (the spine of the game)

Every win adds **pressure points** (lows 0, mids 1, highs 2, Leviathan 3, +1 if a wild was in the win). Points take
the submarine down through six depth levels. Reaching a level:

| Level | Depth | Points | Lows purged | Free spins banked | Lifeline creature |
| --- | --- | --- | --- | --- | --- |
| L0 Sunlight | 0 m | 0 | — | — | none (see 4.4) |
| L1 Twilight | 500 m | 6 | 10 | +2 | 1x1 Lurker |
| L2 Midnight | 2,000 m | 13 | 10 J | +2 | 2x1 Stalker |
| L3 Abyssal Plains | 5,000 m | 32 | 10 J Q | +2 | 2x2 Maelstrom (+ vents switch on) |
| L4 Hadal Trench | 8,000 m | 126 | 10 J Q K | +2 | 3x3 Tentacles |
| L5 Leviathan's Core | 11,000 m | 285 | all five | +4 | the Feeding (section 5) |

- Purged lows are replaced by mids and highs, so **the deeper you go, the richer every spin is**.
- Banked spins are played at the depth reached; the descent continues inside them. The round ends when no spins are
  left. Depth resets for the next paid round.
- **Pressure multiplier**: inside a descent every win is multiplied by 1 + 0.5 per level descended this round
  (L1 x1.5 ... cap x4). A bought bonus starts at its own level with x1. At the Core the larger of this and the Core's x2
  applies (they do not stack).

## 3. Ways to play (modes)

| Mode | Cost | What you get |
| --- | --- | --- |
| Base spin | 1x | Start at L0. |
| xBet Sonar | 2x | Start at L1 (10s already purged, the Lurker armed). |
| Standard bonus buy | 100x | Start at L3 with 6 free spins (vents on). |
| Ultra bonus buy | 350x | Start at the Core, 6x5, 8 free spins: the Feeding. |
| Mystery buy | 200x | 40% the Ultra, 60% the Standard. |

Bonus buys are not offered under the UK and Netherlands profiles.

## 4. Helps during a round

### 4.1 The Leviathan lifeline (the eye and the wild)
At L1 and deeper, when a tumble dies (nothing pays), the Leviathan strikes once per spin: the eye opens behind the
reels and the struck cells turn, then the cascade starts again. What it does depends on depth:
- L1 **Lurker**: one wild; adjacent low runes become mids.
- L2 **Stalker**: a 2x1 wild; adjacent mids become high predators.
- L3 **Maelstrom**: a 2x2 of wilds carrying x2 / x3 / x5.
- L4 **Tentacles**: a 3x3: a wild x3 in the middle, Leviathans and Squids around it.
- **Second breath**: during free spins a strike has a 15% chance to bank +1 spin (max 3 per round).
Frequency (measured): about 3 in 100 base rounds (only once below 500 m), every xBet and every Standard round.
Presentation since 2026-12-19: only the eye (`?worm=1` brings back the lunging body and jaws).

### 4.2 Hydrothermal vents (L3+)
On each tumble, reels 2, 3 and 4 can erupt (15% each in the base game, 32% in bought bonuses, 30% at the Core) with a
x2 (60%) / x3 (30%) / x5 (10%) multiplier on that reel. A way that crosses several vents multiplies them together.
Shown only when a win follows.

### 4.3 Pearls and Ascension (bonus only)
0.1% of cells in bonus play carry a pearl. Pearls collected by wins count up; **5 pearls ascend the round to the Core**
(6x5 grid, x2, the Feeding) whatever the depth.

### 4.4 The Undertow — NOT in the server engine
The Undertow (a block sinks under foam and is refilled) exists only in the canvas's built-in offline simulator
(`slot_engine/static/canvas/index.html`, `engRound`), not in the Python engine (`undertow.py` is not on this branch).
Playing against the server it never happens. Decide: port it to the engine (then recalibrate) or drop it from the page.

### 4.5 The Lure (new)
At the start of a spin the lure may come down and light 1-3 cells on reels 1-3 with x2 / x3 / x5. A win that runs
through lit cells has that cascade step multiplied by the **sum** of the lit cells it used; used lights go out.
- Chance: paid spins 2.6% (1-2 lights, x2/x3 only), free spins won in the base game 9.5%, bought bonuses 13%,
  Core 10%.
- In free spins, unused lights stay lit until used (a cell lit twice adds up, max x10).
- At the Core, a light under the Leviathan is **eaten**: its value is added to the creature's multiplier for good.

### 4.6 Crush depth
A base round that never leaves L0 and returns less than 1% of the stake pays nothing ("crushed by pressure"). It turns
dust wins into silence and was the lever that took base hit frequency from 49% to about 30% (28.5% now).

## 5. The Core bonus: the Feeding ("the Hunger")

The Ultra buy, the Mystery's Ultra, an Ascension or a natural descent to 11,000 m all end here.
- Every Core free spin the Leviathan is **on the board as a wild block**. It dives and surfaces on new cells with each
  new grid (never on reel 1) and holds through that spin's cascades. Cells that paid are spent for the spin. It counts
  as one wild per reel.
- A way through it pays at **its multiplier** instead of the Core's x2: the level's base (x3 / x6 / x10) +1 per spin,
  plus any Lure lights it ate, cap x20.
- **Hunger**: every high predator under it when it lands is eaten. Levels, counted over the whole round:

| Eaten | Size | Base x | Wins |
| --- | --- | --- | --- |
| start | 2x2 | x3 | — |
| 7 | 3x3 | x6 | +2 free spins |
| 24 | 4x4 | x10 | +2 free spins |
| 80 | **the surfacing**: the whole board is the creature for one spin (every cell wild, normal ways) | x10+ | in practice the 15,000x cap; the round ends there |

- A bigger body eats more, so it accelerates toward the next level.
- Measured (40k Ultra rounds): 3x3 around spin 4, 4x4 around spin 8 (93% of rounds), about 12 spins a round,
  surfacing about 1 in 635 rounds; return per spin rises from ~3% to ~12%.

## 6. Celebration rules (presentation, from the engine's numbers)
No celebration for a return at or below the stake; big-win tiers by base bet (15x / 40x / 100x / 500x / max);
skip allowed after 0.5 s (feature intros after 1.5 s); turbo halves timings and is off under UK/DE profiles;
`prefers-reduced-motion` is honoured.

## 7. RTP (target 96.05% of each mode's cost)

| Mode | Full gate (8 seeds) | Long reading | Hit rate | Rounds returning 0 | Under 1x cost |
| --- | --- | --- | --- | --- | --- |
| Base | 95.45 | **95.98 +/-0.54** (12M) | 28.4% | 71.6% | 99.0% |
| xBet | 94.41 | 94.73 +/-0.47 (4.8M) | 76.4% | 43.1% | 97.6% |
| Standard 100x | 96.68 | — | 100% | 0% | 67.4% |
| Ultra 350x | 96.48 | — | 100% | 0% | 73.2% |
| Mystery 200x | 95.07 | — | 100% | 0% | 65.1% |

All modes PASS (2026-12-19); the fast baseline is pinned and unchanged. The game is high-volatility by design: almost
every base round returns less than the stake and the return lives in the rare deep descents (0.3% of base rounds pay
100x or more), so short sessions feel tighter than 96%. Reproduce with `python scripts/math_check.py --full`,
`python scripts/rtp_long.py 2` and `python scripts/ultra_probe.py`; history in `docs/math_calibration.md`.
