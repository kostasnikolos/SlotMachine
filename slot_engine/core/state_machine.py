"""Master Spin State Machine and Event Timeline Generator for The Descent."""

import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple
from slot_engine.config.symbols import (
    SymbolType,
    DepthLevel,
    FeatureBuyType,
    DEPTH_METADATA,
    DEPTH_LEVEL_THRESHOLDS,
    SymbolCategory,
    SYMBOL_CATEGORIES,
)
from slot_engine.config.rtp_profiles import get_active_rtp_profile
from slot_engine.config import features as FEAT
from slot_engine.core.grid import GridMatrix, CellCoordinate
from slot_engine.core.rng import SlotRNG
from slot_engine.core.ways_evaluator import WaysEvaluator, EvaluationSummary
from slot_engine.core.creature import LeviathansMaw
from slot_engine.core.vents import HydrothermalVents
from slot_engine.core.progression import DepthGauge
from slot_engine.core.undertow import Undertow


@dataclass
class SpinEvent:
    step: int
    event_type: str
    data: Dict[str, Any]


@dataclass
class SpinOutcome:
    spin_id: str
    bet: float
    feature_type: FeatureBuyType
    total_payout: float
    payout_multiplier: float
    max_win_capped: bool
    final_depth_level: DepthLevel
    depth_name: str
    total_cascades: int
    events: List[SpinEvent]


class SlotStateMachine:
    """Orchestrates the entire spin lifecycle, cascades, lifelines, and bonuses."""

    def __init__(self, rng: Optional[SlotRNG] = None) -> None:
        self.rng = rng or SlotRNG()
        self.evaluator = WaysEvaluator()
        self.vents = HydrothermalVents()
        self.creature = LeviathansMaw()
        self.undertow = Undertow()
        self.gauge = DepthGauge()

    def _maw_jump(self, grid: GridMatrix, maw: Dict[str, Any]) -> Dict[str, Any]:
        """One spin of the Feeding (v2): jump, eat what is underneath, level up if it has eaten enough. Mutates maw and grid."""
        maw["jumps"] = maw.get("jumps", 0) + 1
        level_now = maw["size"]                         # the level this jump is played at (it may level up after eating)
        surfacing = maw["size"] >= len(FEAT.FEEDING_SIZES)
        if surfacing:
            rows, cols = grid.rows, grid.cols
            spots = [(0, 0)]
            base = FEAT.FEEDING_SURFACE_MULT
        else:
            rows, cols = FEAT.FEEDING_SIZES[maw["size"]]
            spots = [(r, c) for r in range(grid.rows - rows + 1) for c in range(FEAT.FEEDING_FIRST_REEL, grid.cols - cols + 1)]
            base = FEAT.FEEDING_LEVEL_MULT[maw["size"]]
        maw["mult"] = min(FEAT.FEEDING_MULT_CAP, base + FEAT.FEEDING_MULT_STEP * (maw["jumps"] - 1) + maw.get("bonus", 0))
        if maw["pos"] in spots and len(spots) > 1:
            spots.remove(maw["pos"])
        pos = self.rng.random_choice(spots)
        maw["pos"] = pos
        cells = [(pos[0] + dr, pos[1] + dc) for dr in range(rows) for dc in range(cols)]
        eaten = [c for c in cells if SYMBOL_CATEGORIES.get(grid.get_symbol(*c)) == SymbolCategory.HIGH]
        for (r, c) in cells:
            grid.set_symbol(r, c, SymbolType.WILD_MAW)
        spins_added, grew = 0, False
        if surfacing:
            self.gauge.spins_banked = 0                 # the surfacing is the round's last spin
        else:
            maw["eaten"] += len(eaten)
            if eaten and pos not in maw["scars"]:
                maw["scars"].append(pos)
            while maw["size"] < len(FEAT.FEEDING_SIZES) and maw["eaten"] >= FEAT.FEEDING_GROW_AT[maw["size"]]:
                maw["size"] += 1; grew = True
                if maw["size"] >= len(FEAT.FEEDING_SIZES):
                    # it will surface on the next spin: make sure there is one, and nothing after it
                    add = 1 if self.gauge.spins_banked <= 0 else 0
                else:
                    add = FEAT.FEEDING_GROW_SPINS
                spins_added += add
                self.gauge.spins_banked += add
        maw["spins"] = maw.get("spins", 0) + spins_added
        nxt = FEAT.FEEDING_GROW_AT[maw["size"]] if maw["size"] < len(FEAT.FEEDING_GROW_AT) else None
        next_size = list(FEAT.FEEDING_SIZES[maw["size"]]) if maw["size"] < len(FEAT.FEEDING_SIZES) else [grid.rows, grid.cols]
        return {
            "position": list(pos), "size": [rows, cols], "multiplier": maw["mult"], "_cells": cells, "level": level_now, "next_level": maw["size"],
            "eaten_cells": [list(c) for c in eaten], "eaten_total": maw["eaten"], "next_growth_at": nxt,
            "prev_growth_at": (FEAT.FEEDING_GROW_AT[maw["size"] - 1] if 0 < maw["size"] <= len(FEAT.FEEDING_GROW_AT) else 0),
            "grew": grew, "next_size": next_size, "spins_added": spins_added, "surfacing": surfacing,
            "surfaces_next": (maw["size"] >= len(FEAT.FEEDING_SIZES)) and not surfacing,
            "spins_remaining": self.gauge.spins_banked, "scars": [list(c) for c in maw["scars"]], "final": False,
        }

    def _weighted(self, table: Dict[int, int]) -> int:
        """One key of {value: weight}, through the engine's single RNG."""
        roll = self.rng.random_float() * sum(table.values())
        for value, weight in table.items():
            roll -= weight
            if roll < 0:
                return value
        return next(reversed(table))

    def execute_spin(
        self,
        base_bet: float = 1.0,
        feature_buy: FeatureBuyType = FeatureBuyType.NONE
    ) -> SpinOutcome:
        """Executes a complete game round and returns the full JSON-serializable event timeline."""
        spin_id = f"descent_{uuid.uuid4().hex[:12]}"
        rtp_profile = get_active_rtp_profile()
        max_win_cap = base_bet * rtp_profile.max_win_multiplier

        events: List[SpinEvent] = []
        step_counter = 1

        def emit(event_type: str, data: Dict[str, Any]) -> None:
            nonlocal step_counter
            events.append(SpinEvent(step=step_counter, event_type=event_type, data=data))
            step_counter += 1

        # 1. Reset Depth Gauge state for the new spin/round
        self.gauge.reset_for_new_spin(xbet_active=(feature_buy == FeatureBuyType.XBET_SONAR_2X))

        # 2. Initialize Feature Mode or Base Game
        is_bonus = False
        is_ultra = False
        grid_rows, grid_cols = 5, 5

        if feature_buy == FeatureBuyType.XBET_SONAR_2X:
            actual_bet = base_bet * 2.0
            emit("FEATURE_ACTIVATED", {"type": "XBET_SONAR_2X", "cost": actual_bet, "start_level": 1})
        elif feature_buy == FeatureBuyType.STANDARD_BONUS_100X:
            actual_bet = base_bet * 100.0
            is_bonus = True
            self.gauge.starting_level = DepthLevel.LEVEL_3_ABYSS
            self.gauge.current_level = DepthLevel.LEVEL_3_ABYSS
            self.gauge.highest_level = DepthLevel.LEVEL_3_ABYSS
            self.gauge.accumulated_points = DEPTH_LEVEL_THRESHOLDS[DepthLevel.LEVEL_3_ABYSS]
            self.gauge.spins_banked = 6
            emit("FEATURE_ACTIVATED", {"type": "STANDARD_BONUS_100X", "cost": actual_bet, "spins": 6})
        elif feature_buy == FeatureBuyType.ULTRA_BONUS_350X:
            actual_bet = base_bet * 350.0
            is_bonus = True
            is_ultra = True
            grid_cols = 6
            self.gauge.starting_level = DepthLevel.LEVEL_5_CORE
            self.gauge.current_level = DepthLevel.LEVEL_5_CORE
            self.gauge.highest_level = DepthLevel.LEVEL_5_CORE
            self.gauge.accumulated_points = DEPTH_LEVEL_THRESHOLDS[DepthLevel.LEVEL_5_CORE]
            self.gauge.spins_banked = 8
            emit("FEATURE_ACTIVATED", {"type": "ULTRA_BONUS_350X", "cost": actual_bet, "spins": 8, "grid": "6x5"})
            emit("GRID_EXPANSION_6X5", {
                "new_rows": 5,
                "new_cols": 6,
                "new_ways": 15625,
                "doubled_multiplier": 2,
            })
        elif feature_buy == FeatureBuyType.MYSTERY_BUY_200X:
            actual_bet = base_bet * 200.0
            if self.rng.random_float() < 0.40:
                # 40% chance Ultra Bonus (60% Standard) for exact 96% mathematical parity
                is_bonus = True
                is_ultra = True
                grid_cols = 6
                self.gauge.starting_level = DepthLevel.LEVEL_5_CORE
                self.gauge.current_level = DepthLevel.LEVEL_5_CORE
                self.gauge.highest_level = DepthLevel.LEVEL_5_CORE
                self.gauge.accumulated_points = DEPTH_LEVEL_THRESHOLDS[DepthLevel.LEVEL_5_CORE]
                self.gauge.spins_banked = 8
                emit("FEATURE_ACTIVATED", {"type": "MYSTERY_ULTRA_AWARDED", "cost": actual_bet, "spins": 8})
                emit("GRID_EXPANSION_6X5", {
                    "new_rows": 5,
                    "new_cols": 6,
                    "new_ways": 15625,
                    "doubled_multiplier": 2,
                })
            else:
                # 60% chance Standard Bonus
                is_bonus = True
                self.gauge.starting_level = DepthLevel.LEVEL_3_ABYSS
                self.gauge.current_level = DepthLevel.LEVEL_3_ABYSS
                self.gauge.highest_level = DepthLevel.LEVEL_3_ABYSS
                self.gauge.accumulated_points = DEPTH_LEVEL_THRESHOLDS[DepthLevel.LEVEL_3_ABYSS]
                self.gauge.spins_banked = 6
                emit("FEATURE_ACTIVATED", {"type": "MYSTERY_STANDARD_AWARDED", "cost": actual_bet, "spins": 6})
        else:
            actual_bet = base_bet

        grid = GridMatrix(rows=grid_rows, cols=grid_cols)
        total_payout = 0.0
        total_cascades = 0
        max_win_hit = False
        # B. pressure multiplier = the depth gained in this round (1 + PRESSURE_PER_LEVEL per level descended, capped)
        pressure_mult = 1.0
        bite_spins_total = 0
        lure_marks: Dict[Tuple[int, int], int] = {}
        # E. the Feeding: the creature's state for the whole Core round (config/features.py)
        maw: Optional[Dict[str, Any]] = None
        maw_cells: Set[Tuple[int, int]] = set()

        # 2. Main Game Execution Loop (Spins & Cascades)
        while True:
            # Check if this is the start of a free spin from the bank
            is_free_spin = self.gauge.spins_banked > 0
            if is_free_spin:
                self.gauge.consume_spin()

            # Active spin multiplier: base 1x, or 2x in Ultra Mode
            current_spin_base_mult = 2 if (is_ultra or self.gauge.current_level == DepthLevel.LEVEL_5_CORE) else 1
            tumble_step = 0
            undertows_this_spin = 0

            # Re-arm the Leviathan creature assistance for every spin at depth!
            # On a free spin it is an event, not a routine (features.py G); a paid spin at depth is xBet's.
            if self.gauge.current_level > DepthLevel.LEVEL_0_SUNLIGHT:
                self.gauge.pending_lifeline = self.rng.random_float() < (
                    FEAT.LIFELINE_CHANCE_FREE if is_free_spin else FEAT.LIFELINE_CHANCE_XBET)

            current_meta = DEPTH_METADATA[self.gauge.current_level]
            emit("SPIN_STARTED", {
                "is_free_spin": is_free_spin,
                "spins_remaining": self.gauge.spins_banked,
                "depth_level": self.gauge.current_level.value,
                "depth_name": current_meta["name"],
                "depth_meters": current_meta["depth_meters"],
                "spin_multiplier": current_spin_base_mult,
                "lifeline_armed": self.gauge.pending_lifeline,
                "accumulated_points": self.gauge.accumulated_points,
                "purged_symbols": [s.value for s in current_meta.get("purged_symbols", [])],
                "lure_kept": ([{"coord": list(k), "multiplier": v} for k, v in lure_marks.items()]
                              if (FEAT.LURE_KEEP_IN_FREE_SPINS and is_free_spin) else []),
            })

            # Check if entering Ultra Mode (Grid Expansion to 6x5)
            if self.gauge.current_level == DepthLevel.LEVEL_5_CORE and grid.cols < 6:
                grid.expand_grid(5, 6, self.rng, self.gauge.current_level)
                is_ultra = True
                current_spin_base_mult = 2
                emit("GRID_EXPANSION_6X5", {
                    "new_rows": 5,
                    "new_cols": 6,
                    "new_ways": 15625,
                    "doubled_multiplier": 2,
                })

            # Populate initial grid for this spin (Pearls only spawn at Level 3+ or in Bonus mode)
            is_bonus_phase = is_bonus or (self.gauge.current_level >= DepthLevel.LEVEL_3_ABYSS)
            grid.populate(self.rng, self.gauge.current_level, is_bonus=is_bonus_phase)
            feeding = (FEAT.FEEDING_ENABLED and is_free_spin and self.gauge.current_level == DepthLevel.LEVEL_5_CORE)
            maw_cells = set()
            scar_cells: Set[Tuple[int, int]] = set()
            maw_event: Optional[Dict[str, Any]] = None
            maw_surfacing = False
            if feeding:
                if maw is None:
                    maw = {"pos": None, "size": 0, "mult": 0, "eaten": 0, "scars": [], "spins": 0, "jumps": 0, "bonus": 0}
                maw_event = self._maw_jump(grid, maw)
                maw_surfacing = maw_event["surfacing"]
                maw_cells = set(maw_event["_cells"])
                self.gauge.pending_lifeline = False          # at the Core the creature is already on the board
                if self.gauge.spins_banked <= 0 and maw["scars"]:
                    # the last spin: every scar it left opens
                    opened = []
                    for coord in (maw["scars"][-FEAT.FEEDING_FINALE_SCARS:] if FEAT.FEEDING_FINALE_SCARS > 0 else []):
                        if coord not in maw_cells and coord[0] < grid.rows and coord[1] < grid.cols:
                            grid.set_symbol(coord[0], coord[1], SymbolType.WILD_MAW)
                            scar_cells.add(coord); opened.append(list(coord))
                    maw_event["final"] = True
                    maw_event["scars_opened"] = opened
            emit("GRID_DROP", grid.to_dict())
            if maw_event:
                maw_event.pop("_cells")
                maw_event["cells"] = sorted(list(c) for c in maw_cells)
                maw_cells |= scar_cells                      # scars hold their place like the body
                emit("MAW_JUMP", maw_event)

            # D. the Lure: lights on the first reels that multiply the wins running through them (config/features.py)
            # Lights that were not used are kept from one FREE spin to the next (the reference review: "nothing earned is
            # lost"); a paid spin always starts dark. A new light on a lit cell adds to it.
            if not (FEAT.LURE_KEEP_IN_FREE_SPINS and is_free_spin):
                lure_marks = {}
            lure_marks = {k: v for k, v in lure_marks.items() if k[0] < grid.rows and k[1] < grid.cols}
            new_marks: Dict[Tuple[int, int], int] = {}
            # bought bonuses get the deep chances; free spins won in the base game keep the paid-spin chance (the 12M-round
            # reading showed the free-spin chance leaking into the base game's return through its descents)
            lure_chance = (FEAT.LURE_CHANCE_CORE if (is_bonus and self.gauge.current_level == DepthLevel.LEVEL_5_CORE)
                           else FEAT.LURE_CHANCE_FREE if (is_bonus and is_free_spin)
                           else FEAT.LURE_CHANCE_BASE_FREE if is_free_spin else FEAT.LURE_CHANCE_BASE)
            if FEAT.LURE_ENABLED and self.rng.random_float() < lure_chance:
                cells = [(r, c) for r in range(grid.rows) for c in range(min(FEAT.LURE_REELS, grid.cols))]
                count = self._weighted(FEAT.LURE_COUNT_WEIGHTS if is_free_spin else FEAT.LURE_BASE_COUNT_WEIGHTS)
                for coord in self.rng.random_sample(cells, count):
                    new_marks[coord] = self._weighted(FEAT.LURE_MULT_WEIGHTS if is_free_spin else FEAT.LURE_BASE_MULT_WEIGHTS)
                    lure_marks[coord] = min(FEAT.LURE_CELL_CAP, lure_marks.get(coord, 0) + new_marks[coord])
                emit("LURE_DESCENDS", {
                    "marks": [{"coord": list(k), "multiplier": lure_marks[k]} for k in new_marks],
                    "kept": [{"coord": list(k), "multiplier": v} for k, v in lure_marks.items() if k not in new_marks],
                })
            swallowed = [c for c in lure_marks if c in maw_cells] if maw else []      # every spin: kept lights too
            if swallowed:                                # a light under the creature is eaten: it keeps the value
                added = sum(lure_marks.pop(c) for c in swallowed)
                maw["bonus"] = maw.get("bonus", 0) + added
                maw["mult"] = min(FEAT.FEEDING_MULT_CAP, maw["mult"] + added)
                emit("MAW_EATS_LIGHT", {"coords": [list(c) for c in swallowed], "added": added, "multiplier": maw["mult"]})

            # Cascade Tumble Loop for the current spin
            while True:
                total_cascades += 1

                # Hydrothermal Vents check (Only active at Level 3+)
                active_vents = self.vents.trigger_eruptions(
                    self.gauge.current_level,
                    is_bonus=(is_bonus or is_free_spin),
                    rng=self.rng
                )
                if active_vents:
                    emit("VENTS_ERUPTED", {"active_vents": active_vents})

                # Multiplier configuration:
                # Level 5 (Ultra Mode): 2x base multiplier across 6x5 grid (plus Vents & Roaming Wild).
                # Level 0-4: 1x base multiplier (Hydrothermal Vents active at Level 3+).
                if maw is not None and FEAT.FEEDING_CORE_BASE_MULT:
                    active_mult = FEAT.FEEDING_CORE_BASE_MULT      # while it feeds, the Core's multiplier is the creature's own
                elif self.gauge.current_level == DepthLevel.LEVEL_5_CORE or is_ultra:
                    active_mult = 2
                else:
                    active_mult = 1
                in_descent = self.gauge.current_level > self.gauge.starting_level
                if FEAT.PRESSURE_MULT_ENABLED and in_descent:
                    levels_gained = self.gauge.current_level.value - self.gauge.starting_level.value
                    pressure_mult = min(FEAT.PRESSURE_CAP, 1.0 + FEAT.PRESSURE_PER_LEVEL * levels_gained)
                    active_mult = max(active_mult, pressure_mult)      # the Core's fixed 2x and the pressure do not stack

                pay_level = self.gauge.current_level.value
                summary: EvaluationSummary = self.evaluator.evaluate(
                    grid=grid,
                    base_bet=base_bet,
                    column_multipliers=active_vents,
                    global_multiplier=active_mult,
                    min_reels=FEAT.DEPTH_MIN_REELS[pay_level],
                    pay_scale=FEAT.DEPTH_PAY[pay_level],
                    one_per_reel=(maw_cells - scar_cells) if (maw and not maw_surfacing) else None,
                )

                if summary.wins:
                    lure_hits = [c for c in lure_marks if c in set(map(tuple, summary.all_winning_coords))] if lure_marks else []
                    lure_mult = sum(lure_marks[c] for c in lure_hits) if lure_hits else 1
                    # E. a way that runs through the creature is paid at its multiplier instead of the Core's (once per way)
                    maw_mult = 1
                    maw_body = (maw_cells - scar_cells) if maw else set()      # scars pay as plain wilds
                    base_step = summary.total_payout
                    if maw and maw_cells:
                        base_step = 0.0
                        for w in summary.wins:
                            if maw["mult"] > active_mult and any(tuple(c) in maw_body for c in w.winning_coordinates):
                                base_step += w.total_payout * maw["mult"] / active_mult
                                maw_mult = maw["mult"]
                            else:
                                base_step += w.total_payout
                    step_payout = base_step * lure_mult
                    for c in lure_hits:                      # a light is spent by the win that uses it
                        del lure_marks[c]
                    total_payout += step_payout
                    tumble_step += 1

                    # Check Max Win Cap
                    if total_payout >= max_win_cap:
                        total_payout = max_win_cap
                        max_win_hit = True
                        emit("MAX_WIN_CAP_TRIGGERED", {"max_win": max_win_cap})
                        break

                    # Emit Win Event
                    # Add points to Depth Gauge
                    level_events = self.gauge.add_points(summary.total_pressure_points)

                    # Emit Win Event with real-time progression telemetry
                    emit("WIN_EVALUATION", {
                        "wins": [
                            {
                                "symbol": w.symbol.value,
                                "reels": w.reels_matched,
                                "ways": w.ways_count,
                                "payout": w.total_payout,
                                "coords": w.winning_coordinates,
                            }
                            for w in summary.wins
                        ],
                        "step_payout": step_payout,
                        "pay_level": pay_level,
                        "depth_pay": FEAT.DEPTH_PAY[pay_level],
                        "lure_multiplier": lure_mult,
                        "maw_multiplier": maw_mult,
                        "lure_hits": [list(c) for c in lure_hits],
                        "cumulative_payout": total_payout,
                        "points_earned": summary.total_pressure_points,
                        "accumulated_points": self.gauge.accumulated_points,
                        "depth_level": self.gauge.current_level.value,
                        "depth_meters": DEPTH_METADATA[self.gauge.current_level]["depth_meters"],
                        "cascade_multiplier": active_mult,
                        "pressure_multiplier": pressure_mult if (FEAT.PRESSURE_MULT_ENABLED and in_descent) else 1,
                    })

                    for lev_ev in level_events:
                        purged_syms = [s.value for s in DEPTH_METADATA[lev_ev.new_level].get("purged_symbols", [])]
                        emit("LEVEL_UP", {
                            "old_level": lev_ev.old_level.value,
                            "new_level": lev_ev.new_level.value,
                            "name": lev_ev.level_name,
                            "depth": lev_ev.depth_meters,
                            "spins_added": lev_ev.spins_awarded,
                            "accumulated_points": self.gauge.accumulated_points,
                            "purged": purged_syms,
                        })

                    # Check for Pearl Tokens collected on winning cells
                    pearls_on_wins = sum(1 for coord in summary.all_winning_coords if grid.has_pearl(*coord))
                    if pearls_on_wins > 0:
                        ascended = self.gauge.add_pearls(pearls_on_wins)
                        emit("PEARLS_COLLECTED", {
                            "pearls_found": pearls_on_wins,
                            "total_pearls": self.gauge.pearls_collected,
                            "ascension_triggered": ascended,
                        })
                        if ascended and not is_ultra:
                            grid.expand_grid(5, 6, self.rng, DepthLevel.LEVEL_5_CORE)
                            is_ultra = True
                            current_spin_base_mult = 2
                            emit("ULTRA_ASCENSION_ACHIEVED", {
                                "doubled_multiplier": 2,
                                "grid": "6x5",
                            })

                    # Destroy winning symbols and cascade gravity drop
                    cascade_event = grid.destroy_and_cascade(
                        summary.all_winning_coords,
                        self.rng,
                        self.gauge.current_level,
                        is_bonus=is_bonus_phase
                    )
                    # the creature does not fall: the cells it has not used yet hold their place through the tumble. A cell
                    # that paid is spent for this spin (a block that paid on every tumble never stopped: 98.8% of Ultra
                    # rounds reached the 15,000x cap in the first measurement).
                    maw_cells -= set(map(tuple, summary.all_winning_coords))
                    for (mr, mc) in maw_cells:
                        grid.set_symbol(mr, mc, SymbolType.WILD_MAW)
                    emit("CASCADE_DROP", {
                        "removed_coords": cascade_event.removed_coords,
                        "shifted_cells": cascade_event.shifted_cells,
                        "newly_dropped": cascade_event.newly_dropped,
                        "grid": grid.to_dict(),
                    })

                else:
                    # Cascade STALLED (No wins found)
                    # Check if pending Lifeline Creature action is available
                    if self.gauge.pending_lifeline and self.gauge.current_level > DepthLevel.LEVEL_0_SUNLIGHT:
                        creature_ev = self.creature.strike_lifeline(grid, self.gauge.current_level, self.rng)
                        if creature_ev:
                            self.gauge.pending_lifeline = False
                            bite_spins = 0
                            if (FEAT.BITE_RETRIGGER_ENABLED and (is_free_spin or self.gauge.spins_banked > 0)
                                    and bite_spins_total < FEAT.BITE_RETRIGGER_MAX_PER_ROUND
                                    and self.rng.random_float() < FEAT.BITE_RETRIGGER_CHANCE):
                                bite_spins = FEAT.BITE_RETRIGGER_SPINS
                                bite_spins_total += bite_spins
                                self.gauge.spins_banked += bite_spins
                            emit("CREATURE_LIFELINE_STRIKE", {
                                "spins_added": bite_spins,
                                "creature": creature_ev.creature_name,
                                "size": creature_ev.size,
                                "position": creature_ev.top_left_coord,
                                "transmuted": creature_ev.transmuted_coords,
                                "respins_awarded": creature_ev.respins_awarded,
                                "grid": grid.to_dict(),
                            })
                            # Re-ignite cascade tumble loop!
                            continue

                    # F. the Undertow: only when the lifeline did not answer this dead tumble (Level 0, or spent),
                    # never while the Leviathan itself is on the board (the Feeding), at most once per spin
                    if (FEAT.UNDERTOW_ENABLED and not maw and undertows_this_spin < FEAT.UNDERTOW_MAX_PER_SPIN
                            and self.undertow.roll(self.rng, self.gauge.current_level, bonus_phase=(is_bonus or is_free_spin))):
                        undertow_ev = self.undertow.strike(grid, self.gauge.current_level, self.rng)
                        if undertow_ev:
                            undertows_this_spin += 1
                            emit("UNDERTOW", undertow_ev.to_dict(grid))
                            continue

                    # No more actions for this spin step
                    break

            if max_win_hit:
                break

            # If there are no more banked spins, game round finishes!
            if self.gauge.spins_banked <= 0:
                break

        # 3. Final Settlement
        # A. crush depth: a base-game round that never left the Sunlight Zone and returns dust is crushed by pressure
        if (FEAT.CRUSH_DEPTH_ENABLED and feature_buy == FeatureBuyType.NONE
                and self.gauge.highest_level == DepthLevel.LEVEL_0_SUNLIGHT
                and 0.0 < total_payout < FEAT.CRUSH_THRESHOLD_X * actual_bet):
            emit("PRESSURE_CRUSH", {"crushed_payout": round(total_payout, 4), "threshold_x": FEAT.CRUSH_THRESHOLD_X})
            total_payout = 0.0
        final_meta = DEPTH_METADATA[self.gauge.current_level]
        emit("SPIN_COMPLETE", {
            "total_payout": round(total_payout, 4),
            "final_multiplier": round(total_payout / actual_bet, 2),
            "final_level": self.gauge.current_level.value,
            "depth_meters": final_meta["depth_meters"],
        })

        return SpinOutcome(
            spin_id=spin_id,
            bet=actual_bet,
            feature_type=feature_buy,
            total_payout=round(total_payout, 4),
            payout_multiplier=round(total_payout / actual_bet, 2),
            max_win_capped=max_win_hit,
            final_depth_level=self.gauge.current_level,
            depth_name=final_meta["name"],
            total_cascades=total_cascades,
            events=events,
        )
