"""The Undertow: a helping feature that drags a small block of symbols under on a dead tumble.

On a stalled tumble (no wins) that the Leviathan lifeline did not answer (Level 0, or the lifeline already spent this
spin), a 1x2, 2x1 or 2x2 block that holds no wild sinks into the water and fresh symbols surface in its place, after
which the tumble is evaluated again. The state machine decides *when* (config/features.py F); this module decides
*where* and *what*. Ported back to the server engine on 2026-12-19: until then it only existed in the canvas page's
built-in offline simulator (`engUndertow` in slot_engine/static/canvas/index.html), so real play never saw it.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from slot_engine.config import features as FEAT
from slot_engine.config.symbols import DepthLevel, SymbolType
from slot_engine.config.weights import LEVEL_WEIGHT_DISTRIBUTIONS
from slot_engine.core.grid import CellCoordinate, GridMatrix
from slot_engine.core.rng import SlotRNG


@dataclass
class UndertowEvent:
    position: CellCoordinate          # top-left (row, col)
    size: Tuple[int, int]             # (height, width)
    swapped: List[Dict[str, Any]]     # {"coord": [r, c], "old_symbol": str, "new_symbol": str}

    def to_dict(self, grid: GridMatrix) -> Dict[str, Any]:
        return {"block": {"position": list(self.position), "size": list(self.size)}, "swapped": self.swapped, "grid": grid.to_dict()}


def _weighted(rng: SlotRNG, table: Dict[Any, float]) -> Any:
    total = sum(table.values())
    roll = rng.random_float() * total
    for value, weight in table.items():
        roll -= weight
        if roll < 0:
            return value
    return next(reversed(table))


class Undertow:
    """Sinks a block of symbols and surfaces replacements."""

    @staticmethod
    def chance_key(level: DepthLevel, bonus_phase: bool) -> str:
        """"core" at Level 5, "bonus" in free spins / bought bonuses, "deep" on a paid spin at Level 1-4, else "base"."""
        if level == DepthLevel.LEVEL_5_CORE:
            return "core"
        if bonus_phase:
            return "bonus"
        return "deep" if level > DepthLevel.LEVEL_0_SUNLIGHT else "base"

    def roll(self, rng: SlotRNG, level: DepthLevel, bonus_phase: bool) -> bool:
        """True when the undertow triggers on this eligible dead tumble. No RNG is used when the chance is 0."""
        chance = FEAT.UNDERTOW_CHANCE[self.chance_key(level, bonus_phase)]
        return chance > 0 and rng.random_float() < chance

    def strike(self, grid: GridMatrix, level: DepthLevel, rng: SlotRNG) -> Optional[UndertowEvent]:
        """Pick a block that holds no wild and replace its symbols. None if no block fits."""
        h, w = _weighted(rng, {k: v for k, v in FEAT.UNDERTOW_BLOCKS.items() if v > 0})
        # wilds (and the multipliers that ride on them) are the player's help: the undertow works around them
        spots = [(r, c) for r in range(grid.rows - h + 1) for c in range(grid.cols - w + 1)
                 if all(grid.get_symbol(r + dr, c + dc) != SymbolType.WILD_MAW and (r + dr, c + dc) not in grid.multipliers
                        for dr in range(h) for dc in range(w))]
        if not spots:
            return None
        r0, c0 = rng.random_choice(spots)
        allowed = LEVEL_WEIGHT_DISTRIBUTIONS[level]
        swapped: List[Dict[str, Any]] = []
        for dr in range(h):
            for dc in range(w):
                r, c = r0 + dr, c0 + dc
                old = grid.get_symbol(r, c)
                pool = {s: wt for s, wt in FEAT.UNDERTOW_SYMBOL_WEIGHTS.items() if wt > 0 and s != old and allowed.get(s, 0) > 0}
                new = _weighted(rng, pool)
                grid.set_symbol(r, c, new)
                swapped.append({"coord": [r, c], "old_symbol": old.value, "new_symbol": new.value})
        return UndertowEvent(position=(r0, c0), size=(h, w), swapped=swapped)
