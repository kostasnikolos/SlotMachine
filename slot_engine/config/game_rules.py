"""game_rules.py - every number the in-game rules panel (static/canvas/rules.js) prints, read from the live config, so the
rules a player reads can never drift from the engine. The RTP per mode is the last full gate's measurement, written by
scripts/publish_rtp.py into measured_rtp.json."""
import json
from pathlib import Path
from typing import Any, Dict

from slot_engine.config import features as F
from slot_engine.config.rtp_profiles import FEATURE_BUY_COSTS, get_active_rtp_profile
from slot_engine.config.symbols import DEPTH_LEVEL_THRESHOLDS, DEPTH_METADATA, SYMBOL_PAYTABLE, SYMBOL_PRESSURE_POINTS

MEASURED = Path(__file__).with_name("measured_rtp.json")


def rules_payload() -> Dict[str, Any]:
    prof = get_active_rtp_profile()
    measured = json.loads(MEASURED.read_text()) if MEASURED.exists() else {}
    return {
        "target_rtp": round(prof.target_rtp * 100, 2),
        "max_win": prof.max_win_multiplier,
        "measured": measured,
        "costs": {k.value: v for k, v in FEATURE_BUY_COSTS.items()},
        "pays": {s.value: p for s, p in SYMBOL_PAYTABLE.items()},
        "points": {s.value: p for s, p in SYMBOL_PRESSURE_POINTS.items()},
        "levels": [{
            "name": DEPTH_METADATA[lv]["name"], "meters": DEPTH_METADATA[lv]["depth_meters"], "points": DEPTH_LEVEL_THRESHOLDS[lv],
            "spins": DEPTH_METADATA[lv]["spins_awarded_natural"], "purged": [s.value for s in DEPTH_METADATA[lv]["purged_symbols"]],
            "pay": F.DEPTH_PAY[lv.value], "min_reels": F.DEPTH_MIN_REELS[lv.value],
        } for lv in DEPTH_LEVEL_THRESHOLDS],
        "crush": F.CRUSH_THRESHOLD_X if F.CRUSH_DEPTH_ENABLED else 0,
        "pressure_per_level": F.PRESSURE_PER_LEVEL, "pressure_cap": F.PRESSURE_CAP,
        "lifeline_free": F.LIFELINE_CHANCE_FREE, "lifeline_xbet": F.LIFELINE_CHANCE_XBET,
        "feeding": {"sizes": F.FEEDING_SIZES, "mult": F.FEEDING_LEVEL_MULT, "at": F.FEEDING_GROW_AT, "spins": F.FEEDING_GROW_SPINS,
                    "step": F.FEEDING_MULT_STEP, "cap": F.FEEDING_MULT_CAP},
        "lure_cap": F.LURE_CELL_CAP,
    }
