# Owner brief — what Kostas has approved and rejected

Read this before every review. It is the owner's own verdicts, in his words where they exist (translated from Greek),
newest first. A review that contradicts a line here is wrong unless it says why the line no longer applies.
Add to it whenever the owner judges something; never delete a verdict, mark it superseded.

## The bar

Reference slots he names as what he likes: **Nolimit City** — *Beheaded* (the zone that GROWS 1x1 -> 2x2 -> 3x3 as souls
are collected: "I like that a lot"), *Mental*, *Das xBoot*, *Blood & Shadow 2*, *San Quentin*, *Tombstone RIP*;
**Push Gaming** — *Razor Returns*. The look: dark, painterly, desaturated, horror-industrial, one cyan light
(`docs/art_bible.md`). "It must look real, dark and terrifying, not fake." No boxes or panels for effects.

## Approved (keep, extend, do not redo)

- 2026-12-19 (later) The Feeding's painted creature on the board: "nice, the image you added". The growing multiplier:
  good, "but better a mechanism that wins the next spin, like getting to the last level at the start, or wins the
  bigger wild, like Beheaded's Tzantza spins: a chance of a huge wild as big as the whole screen". (-> v2, the Hunger.)
- 2026-12-19 The Lure and the Feeding stills after six review rounds: no objection raised.
- 2026-12-19 The **eye** that appears at intervals in normal spins and gives a wild (`lev_eye` hero shot): "I like this
  animation very much." He wants MORE moments of this kind that trigger other things (-> the Lure).
- 2026-12-19 "I like the current result very much" (the canvas front end as of this date, with the clips in).
- 2026-12-19 The **Leviathan pass** clip: "the video is very good". As a background pass, not a full-screen screen.
- 2026-12-19 The **win-seam crack** sound: "nice", after it was lowered 6 dB and its top rolled off ("yes, good").
- 2026-12-19 Idea A for the Ultra bonus: a wild that **stays, jumps, grows and gains multiplier** ("nice that it grows").
- 2026-12-19 The **Lure**: a new feature with multipliers ("yes, build it").
- 2026-11-14 The **mixed symbol set** (carved basalt runes + the earlier creature/equipment/Wild medallions).
- 2026-11-03 The Leviathan as **2.5D painted hero shots** ("the Nolimit way"), not a real-time 3D tube.
- Background ambience sound: liked.

## Rejected (do not bring back)

- 2026-12-19 (late) In the help (the strike that gives wilds), the lunging serpent and the jaws biting the cells: "a
  bit fake, keep only the eye". The eye stays open behind the reels through the bite; `?worm=1` shows the old version.
- 2026-12-19 (later) The wilds showing on the new grid BEFORE the creature arrives on them: "wrong, they must be in
  sync". The animal must be there when its wilds are.
- 2026-12-19 (later) The Feeding v1 (a block whose multiplier only ticks up every spin): "it looks a bit like Wild
  Potato / King Potato". It must level up and win things (spins, size), with a dream at the top.
- 2026-12-25 A bought bonus that **plays endlessly, with many spins and small wins**. He wants fewer hits, fewer re-triggered
  respins and stronger wins; the helps must not bring wilds all the time.
- 2026-12-19 The **Ultra (super) bonus as it is**: "a bit boring... not just 4 wilds on every hit... the same on every
  line. It has to scale. The adrenaline has to rise gradually."
- 2026-12-19 **Bubble sounds**: "the sounds are not scary, we definitely don't want bubbles." Scary = chain dragging and
  cut off abruptly, metal, dread. Synthetic-only sound reads as fake; real recordings layered in are the route.
- 2026-12-19 A crack that is **too loud, "like a shotgun"**. Impacts must not jump out of the mix.
- 2026-12-19 The Leviathan's **head too big**; the **tail joint visibly two pieces**; a full-screen creature clip that is
  "too big for the slot".
- 2026-11-04 "Just the teeth biting the symbols isn't nice": the bite must show the animal, a whole figure.
- Earlier: "the hitting is too fast", "slow down" (pacing must stay readable); stage_v2 and cut-out Gemini symbols in
  game; anything that looks like a web dashboard; empty seats / blocker symbols where purged lows were.

## Hard rules (not taste)

- The engine owns outcomes; any engine change must pass `python scripts/math_check.py --full` (every mode within
  +/-2 pts of 96.05% of its cost) and re-pin the baseline on purpose. `pytest tests/` stays green.
- Never celebrate a return at or below the stake; feature intros skippable after 1.5 s; idle life never during a cycle;
  honour `prefers-reduced-motion`; turbo halves timings.
- Free tools only unless he says otherwise (Gemini API image quota is 0 on his key: paintings come from the Gemini app).
- Preview changes behind a URL switch where they alter the look of the whole game; never delete existing features.
- Commit or push only when he asks.

## Review rounds so far (not the owner's verdicts: the reviewers')

2026-12-19, six rounds on the Lure, the Feeding and the clips, all judged from stills (nobody has judged motion or
sound). Every round returned FAIL with a shorter list; the idle Leviathan pass PASSED in round 4. What the reviewers
kept asking for, in order: painted art instead of CG; no boxes, plates, rings or captions; the animal must stay whole
when it pays; one animal growing, not paintings swapping; bone teeth in dark red, not a pink tint; nothing covering a
lit symbol. Still open after round 6: the Core bonus skin has a red vector frame instead of the painted steel one
(older than today); bubble rings in the game's own win particles (index.html, older than today; the owner rejected
bubble SOUNDS, the picture is his call); the cage clip reads as CG to the reviewer, the owner has kept it on.
