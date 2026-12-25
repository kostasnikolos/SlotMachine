# RTP mathematics, section by section

Config of 2026-12-25. Every table here is printed by a script, so it can be reproduced and must be refreshed after any
change to `slot_engine/config/`. Player-facing rules are in the game itself (the (i) button, `static/canvas/rules.js`);
how each mechanic behaves is in `GAME_MECHANICS.md`; the history of the tuning is in `math_calibration.md`.

## 1. The whole game

RTP = total paid / total cost, over very many rounds. Target **96.05%** of each mode's own price.

| | Base 1x | xBet 2x | Standard 100x | Mystery 200x | Ultra 350x |
| --- | --- | --- | --- | --- | --- |
| **RTP %** | 95.10 | 96.69 | 94.67 | 96.59 | 96.06 |
| standard error | 0.95 | 1.11 | 0.77 | 0.93 | 0.87 |
| rounds simulated | 6,000,000 | 1,440,000 | 56,000 | 48,000 | 40,000 |
| rounds that pay anything, % | 25.6 | 75.0 | 99.9 | 99.9 | 100.0 |
| spins in a round | 1.11 | 1.19 | 7.38 | 8.40 | 9.88 |

- Read an RTP as value +/- 2 standard errors. Every mode's interval contains 96.05: with these samples none of them can be
  told apart from the target, and none is known to better than about 2 points.
- These seeds were not used for tuning. The pass/fail gate (`math_check.py --full`) is a smaller sample with fixed seeds.
- Theory check: Mystery = (0.6 x 100 x Standard + 0.4 x 350 x Ultra) / 200, which gives 95.6% from the two columns beside it.

## 2. The value of one win

    win = symbol pay(reels) x DEPTH_PAY[depth] x ways x level multiplier x Lure lights

- **ways** = the product, over the reels the symbol crosses, of the matching cells on that reel. A Wild counts as a match; a
  Wild carrying x2/x3/x5 counts that many times; a vent multiplies its reel's count.
- **level multiplier** = the larger of the depth multiplier (1 + 0.5 per level descended, at most x4) and, at the Core, x2;
  a way through the creature uses the Hunger's multiplier instead.
- A win must cross `DEPTH_MIN_REELS` reels: 3 down to 2,000 m, 4 at 5,000 and 8,000 m, all 6 at the Core.

Because `DEPTH_PAY` multiplies every win at its depth and changes nothing else, the RTP is linear in it (apart from capped and crushed
rounds). `scripts/pay_solver.py` measures the return per unit at each depth:

| Return per unit of DEPTH_PAY | L0 | L1 | L2 | L3 | L4 | L5 |
| --- | --- | --- | --- | --- | --- | --- |
| DEPTH_PAY in use | 9.4 | 9.4 | 9.4 | 4.15 | 5.2 | 1.9 |
| Base | 1.14 | 0.28 | 0.55 | 9.95 | 6.75 | 0.57 |
| xBet | | 1.65 | 0.80 | 10.41 | 5.49 | 0.48 |
| Standard | | | | 9.22 | 10.12 | 2.36 |
| Ultra | | | | | | 48.10 |

Example, Standard: 9.22 x 4.15 + 10.12 x 5.2 + 2.36 x 1.9 = 95.4, plus 0.5 from rounds that reached the cap.

## 3. By depth

Points of RTP paid at each depth. They add up to the mode's RTP.

| | Base 1x | xBet 2x | Standard 100x | Mystery 200x | Ultra 350x |
| --- | --- | --- | --- | --- | --- |
| 0 m | 10.7 | 0.0 | 0.0 | 0.0 | 0.0 |
| 500 m | 2.6 | 15.6 | 0.0 | 0.0 | 0.0 |
| 2,000 m | 5.1 | 7.5 | 0.0 | 0.0 | 0.0 |
| 5,000 m | 41.3 | 43.8 | 38.8 | 11.6 | 0.0 |
| 8,000 m | 33.9 | 29.1 | 51.4 | 16.1 | 0.0 |
| 11,000 m, the Core | 1.0 | 0.7 | 4.4 | 65.3 | 90.7 |
| rounds that hit the 15,000x cap | 0.5 | 0.0 | 0.0 | 3.6 | 5.4 |

How deep a round gets (deepest level, % of rounds):

| | Base 1x | xBet 2x | Standard 100x | Mystery 200x | Ultra 350x |
| --- | --- | --- | --- | --- | --- |
| 0 m | 97.08 | 0.00 | 0.00 | 0.00 | 0.00 |
| 500 m | 1.57 | 93.88 | 0.00 | 0.00 | 0.00 |
| 2,000 m | 0.71 | 4.23 | 0.00 | 0.00 | 0.00 |
| 5,000 m | 0.49 | 1.59 | 62.85 | 37.39 | 0.00 |
| 8,000 m | 0.13 | 0.28 | 33.85 | 20.45 | 0.00 |
| 11,000 m | 0.01 | 0.01 | 3.30 | 42.16 | 100.00 |

A base round reaches the free spins at 5,000 m or deeper about once in 157 spins, and those rounds carry most of the return.

## 4. By what started the chain

A chain is the drop and the cascades after it, until a help restarts it. These also add up to the RTP (without capped rounds).

| | Base 1x | xBet 2x | Standard 100x | Mystery 200x | Ultra 350x |
| --- | --- | --- | --- | --- | --- |
| the drop itself | 28.3 | 23.5 | 21.4 | 70.4 | 90.7 |
| the Leviathan's help | 65.4 | 72.3 | 72.7 | 22.4 | 0.0 |
| the Undertow | 0.9 | 0.9 | 0.5 | 0.1 | 0.0 |

The help is the largest single source of money below the surface: its Wilds complete the ways. In the Core it never
strikes, because the creature is already on the board.

## 5. By multiplier

What would be missing if that one multiplier were x1 on the same boards. One win can carry several, so these overlap and
must **not** be added together.

| | Base 1x | xBet 2x | Standard 100x | Mystery 200x | Ultra 350x |
| --- | --- | --- | --- | --- | --- |
| Hydrothermal vents | 56.4 | 54.7 | 69.9 | 65.6 | 62.6 |
| Depth, Core x2 and Hunger | 51.6 | 42.5 | 20.9 | 63.4 | 80.7 |
| The Lure | 4.2 | 4.2 | 15.5 | 16.1 | 16.1 |

## 6. How the return is spread

Share of rounds / points of RTP, by what the round paid compared with its price.

| | Base 1x | xBet 2x | Standard 100x | Mystery 200x | Ultra 350x |
| --- | --- | --- | --- | --- | --- |
| pays nothing | 74.44% / 0.0 | 24.95% / 0.0 | 0.12% / 0.0 | 0.10% / 0.0 | 0.00% / 0.0 |
| under 0.1x | 0.00% / 0.0 | 33.26% / 1.5 | 20.87% / 1.1 | 22.31% / 1.0 | 0.44% / 0.0 |
| 0.1x to 1x | 22.19% / 7.5 | 36.42% / 10.9 | 52.63% / 20.0 | 44.61% / 21.2 | 71.14% / 39.9 |
| 1x to 5x | 2.48% / 4.7 | 3.69% / 6.8 | 23.60% / 49.7 | 31.55% / 59.6 | 27.65% / 45.6 |
| 5x to 20x | 0.38% / 3.5 | 0.90% / 9.8 | 2.67% / 20.6 | 1.34% / 10.1 | 0.62% / 4.6 |
| 20x to 100x | 0.31% / 14.9 | 0.60% / 26.0 | 0.10% / 3.3 | 0.08% / 4.6 | 0.15% / 5.9 |
| 100x and over | 0.19% / 64.5 | 0.18% / 41.7 | 0.00% / 0.0 | 0.00% / 0.0 | 0.00% / 0.0 |

- Base: 0.19% of rounds pay 100x or more and carry 64 of the 95 points. A short session without one of them runs far below 96%.
- Bought bonuses: about 74% of Standard and 72% of Ultra rounds return less than their price.

## 7. Pace of the bought bonuses (2026-12-25)

The owner's note was that a bought bonus played endlessly, with many spins and small wins. Before (2,000 rounds each) and after
(1,200 rounds each), `scripts/round_profile.py`:

| | Standard before | Standard now | Ultra before | Ultra now |
| --- | --- | --- | --- | --- |
| Winning steps in a round | 33.4 | 10.4 | 36.4 | 10.0 |
| Winning steps in a spin | 3.97 | 1.40 | 3.06 | 1.01 |
| Spins in a round | 8.4 | 7.4 | 11.9 | 9.9 |
| Spins that pay nothing | 6% | 33% | 6% | 25% |
| The Leviathan's helps in a round | 8.6 | 3.2 | | |
| Typical (median) winning step, % of price | 0.19 | 1.13 | 0.27 | 2.63 |
| Rounds paying 5x the price or more | 0.6% | 3.6% | 0.3% | 0.4% |
| Median round, x price | 0.68 | 0.33 | 0.75 | 0.69 |

The price of it: the Standard buy is more volatile. Its typical round now returns a third of the price, not two thirds.

## 8. Which dial moves what

| Dial (`slot_engine/config/`) | Moves |
| --- | --- |
| `DEPTH_PAY[0..2]` | Base and xBet only |
| `DEPTH_PAY[3]`, `[4]` | Standard and Mystery, and Base and xBet through their descents |
| `DEPTH_PAY[5]` | Ultra and Mystery |
| `LIFELINE_CHANCE_XBET` | xBet only, about 0.9 points per 0.01 |
| `LIFELINE_CHANCE_FREE` | the pace of every free spin below the surface, and its return |
| `DEPTH_LEVEL_THRESHOLDS[3]` | how often the base game reaches its free spins; very strong (24 instead of 32: 1 in 125 instead of 1 in 320) |
| `FEEDING_GROW_AT[2]` | how often the whole-board spin comes in the Ultra; very strong and noisy |

## 9. Reproduce

    python scripts/math_check.py --full --json artifacts/math_gate_full.json    # pass/fail, about 3 minutes
    python scripts/rtp_sections.py 4                                            # sections 1, 3, 4, 5, 6, about 6 minutes
    python scripts/pay_solver.py 5                                              # section 2
    python scripts/round_profile.py 200                                         # section 7
    python scripts/publish_rtp.py                                               # puts section 1 in the game's rules panel

Only the `default` profile (96.05%) is calibrated. The page's offline simulator (`?engine=local`, used when the server cannot be
reached) still runs older maths and none of this applies to it.
