"""The Lure and the Feeding (slot_engine/config/features.py D, E): what the event timeline must always satisfy."""
from slot_engine.config import features as FEAT
from slot_engine.config.symbols import FeatureBuyType
from slot_engine.core.rng import SlotRNG
from slot_engine.core.state_machine import SlotStateMachine


def _rounds(mode, n, seed):
    sm = SlotStateMachine(rng=SlotRNG(seed=seed))
    for _ in range(n):
        o = sm.execute_spin(1.0, feature_buy=mode)
        yield o, [e if isinstance(e, dict) else e.__dict__ for e in o.events]


def test_step_payouts_add_up_to_the_round():
    for mode, n in ((FeatureBuyType.NONE, 4000), (FeatureBuyType.STANDARD_BONUS_100X, 200), (FeatureBuyType.ULTRA_BONUS_350X, 200)):
        for o, ev in _rounds(mode, n, 21):
            total = 0.0
            for e in ev:
                if e["event_type"] == "WIN_EVALUATION":
                    total += e["data"]["step_payout"]
                if e["event_type"] == "PRESSURE_CRUSH":
                    total = 0.0
            if not o.max_win_capped:
                assert abs(total - o.total_payout) < 1e-2


def test_lure_lights_stay_on_the_first_reels_and_pay_their_sum():
    seen = 0
    for _, ev in _rounds(FeatureBuyType.STANDARD_BONUS_100X, 300, 8):
        lit = {}
        for e in ev:
            d = e["data"]
            if e["event_type"] == "SPIN_STARTED":
                lit = {tuple(m["coord"]): m["multiplier"] for m in d["lure_kept"]}      # free spins keep unused lights
            if e["event_type"] == "LURE_DESCENDS":
                seen += 1
                for m in d["marks"] + d["kept"]:
                    assert m["coord"][1] < FEAT.LURE_REELS and 2 <= m["multiplier"] <= FEAT.LURE_CELL_CAP
                    lit[tuple(m["coord"])] = m["multiplier"]
            if e["event_type"] == "MAW_EATS_LIGHT":
                for c in d["coords"]:
                    lit.pop(tuple(c))
            if e["event_type"] == "WIN_EVALUATION" and d["lure_multiplier"] > 1:
                assert d["lure_multiplier"] == sum(lit.pop(tuple(c)) for c in d["lure_hits"])
    assert seen > 50


def test_feeding_levels_up_and_never_loses_what_it_earned():
    """v2, the Hunger: the block jumps every Core spin, grows by levels (+spins each), never shrinks, and the surfacing
    (the whole board, the round's last spin) only comes after the last threshold."""
    reached = {0: 0, 1: 0, 2: 0, 3: 0}
    for o, ev in _rounds(FeatureBuyType.ULTRA_BONUS_350X, 400, 9):
        jumps = [e["data"] for e in ev if e["event_type"] == "MAW_JUMP"]
        assert len(jumps) >= 8                                   # every Core spin has the creature on the board
        assert not any(e["event_type"] == "CREATURE_LIFELINE_STRIKE" for e in ev)
        last_mult, last_level, last_pos, eaten = 0, 0, None, 0
        for i, j in enumerate(jumps):
            rows, cols = j["size"]
            r, c = j["position"]
            if j["surfacing"]:
                assert [rows, cols] == [5, 6] and j is jumps[-1]  # the whole board, and nothing after it
                assert eaten >= FEAT.FEEDING_GROW_AT[-1]
            else:
                assert c >= FEAT.FEEDING_FIRST_REEL and r + rows <= 5 and c + cols <= 6
                assert [rows, cols] == list(FEAT.FEEDING_SIZES[j["level"]])
                assert j["position"] != last_pos                 # it jumps
            assert j["level"] >= last_level                      # it never shrinks
            assert j["multiplier"] >= last_mult and j["multiplier"] <= FEAT.FEEDING_MULT_CAP
            if j["grew"] and not j["surfaces_next"]:
                assert j["spins_added"] == FEAT.FEEDING_GROW_SPINS
            eaten = j["eaten_total"]
            last_mult, last_level, last_pos = j["multiplier"], j["level"], j["position"]
        assert jumps[0]["multiplier"] == FEAT.FEEDING_LEVEL_MULT[0]
        reached[jumps[-1]["next_level"]] += 1
    assert reached[1] + reached[2] + reached[3] > 380             # nearly every round levels up at least once


def test_undertow_answers_dead_tumbles_once_per_spin_and_never_drags_wilds():
    """The Undertow (features.py F), back in the server engine: a 1x2 / 2x1 / 2x2 block with no wild is swapped for
    fresh symbols, at most once per spin, never while the Leviathan is on the board (the Feeding)."""
    seen = 0
    for mode, n in ((FeatureBuyType.NONE, 3000), (FeatureBuyType.STANDARD_BONUS_100X, 100), (FeatureBuyType.ULTRA_BONUS_350X, 60)):
        for _, ev in _rounds(mode, n, 13):
            grid, per_spin = None, 0
            for e in ev:
                t, d = e["event_type"], e["data"]
                if t == "SPIN_STARTED":
                    per_spin = 0
                if t in ("GRID_DROP", "CASCADE_DROP", "CREATURE_LIFELINE_STRIKE", "MAW_JUMP"):
                    g = d.get("grid") if t != "GRID_DROP" else d
                    if g:
                        grid = g["grid"]
                if t == "UNDERTOW":
                    assert mode != FeatureBuyType.ULTRA_BONUS_350X
                    seen += 1; per_spin += 1
                    assert per_spin <= FEAT.UNDERTOW_MAX_PER_SPIN
                    h, w = d["block"]["size"]
                    assert (h, w) in FEAT.UNDERTOW_BLOCKS and len(d["swapped"]) == h * w
                    for sw in d["swapped"]:
                        r, c = sw["coord"]
                        assert sw["old_symbol"] != "WILD_MAW" and sw["new_symbol"] != sw["old_symbol"]
                        assert d["grid"]["grid"][r][c] == sw["new_symbol"]
                        if grid:
                            assert grid[r][c] == sw["old_symbol"]
                    grid = d["grid"]["grid"]
    assert seen > 100


def test_the_deep_needs_more_reels_and_pays_its_own_scale():
    """features.py G: no win crosses fewer reels than its depth asks for, every pay carries the depth's scale, and the help is
    armed on every new depth but only on some of the other free spins."""
    from slot_engine.config.symbols import SYMBOL_PAYTABLE, SymbolType
    armed = spins = 0
    for mode, n in ((FeatureBuyType.NONE, 3000), (FeatureBuyType.STANDARD_BONUS_100X, 200), (FeatureBuyType.ULTRA_BONUS_350X, 60)):
        for _, ev in _rounds(mode, n, 31):
            for e in ev:
                d = e["data"]
                if e["event_type"] == "SPIN_STARTED" and mode == FeatureBuyType.STANDARD_BONUS_100X:
                    spins += 1
                    armed += d["lifeline_armed"]
                if e["event_type"] == "WIN_EVALUATION":
                    assert d["depth_pay"] == FEAT.DEPTH_PAY[d["pay_level"]]
                    for w in d["wins"]:
                        assert w["reels"] >= FEAT.DEPTH_MIN_REELS[d["pay_level"]]
    assert 0.3 < armed / spins < 0.5


def test_the_rules_panel_reads_the_live_config():
    from slot_engine.config.game_rules import rules_payload
    r = rules_payload()
    assert [lv["pay"] for lv in r["levels"]] == FEAT.DEPTH_PAY
    assert r["feeding"]["at"] == FEAT.FEEDING_GROW_AT and r["target_rtp"] == 96.05
