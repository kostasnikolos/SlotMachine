"""Symbol definitions, paytable multipliers, and depth metadata for The Descent."""

from enum import Enum
from typing import Dict, List, Any


class SymbolCategory(str, Enum):
    LOW = "LOW"
    MID = "MID"
    HIGH = "HIGH"
    APEX = "APEX"
    WILD = "WILD"
    SPECIAL = "SPECIAL"


class SymbolType(str, Enum):
    # Low-paying oceanic runes (0 pressure points)
    LOW_10 = "LOW_10"
    LOW_J = "LOW_J"
    LOW_Q = "LOW_Q"
    LOW_K = "LOW_K"
    LOW_A = "LOW_A"

    # Mid-paying expedition equipment (1 pressure point)
    MID_HELMET = "MID_HELMET"
    MID_COMPASS = "MID_COMPASS"

    # High-paying abyssal predators (2 pressure points)
    HIGH_VIPER = "HIGH_VIPER"
    HIGH_ANGLER = "HIGH_ANGLER"
    HIGH_SQUID = "HIGH_SQUID"

    # Apex Eldritch Core (3 pressure points)
    HIGH_LEVIATHAN = "HIGH_LEVIATHAN"

    # Special Symbols
    WILD_MAW = "WILD_MAW"          # Wild substitute (5 pressure points)
    PEARL_TOKEN = "PEARL_TOKEN"    # Overlay token in Bonus (Ascension trigger)
    DEAD_SEDIMENT = "DEAD_SEDIMENT"# Abyssal Blocker / Silt (destroyed by adjacent wins)


class DepthLevel(int, Enum):
    LEVEL_0_SUNLIGHT = 0   # 0m, Base state
    LEVEL_1_TWILIGHT = 1   # 500m, 6 pts, 10 removed, 1x1 Maw, +2 spins
    LEVEL_2_MIDNIGHT = 2   # 2,000m, 13 pts, J removed, 2x1 Maw, +2 spins
    LEVEL_3_ABYSS = 3      # 5,000m, 32 pts, Q removed, 2x2 Maw, Vents active (Standard Bonus)
    LEVEL_4_HADAL = 4      # 8,000m, 126 pts, K removed, 3x3 Tentacle xSplit, +2 spins
    LEVEL_5_CORE = 5       # 11,000m, 285 pts, A removed, 6x5 grid, Ultra Bonus (8 spins)


class FeatureBuyType(str, Enum):
    NONE = "NONE"
    XBET_SONAR_2X = "XBET_SONAR_2X"                 # 2.0x bet (starts at Level 1 with 10s removed)
    STANDARD_BONUS_100X = "STANDARD_BONUS_100X"     # 100x bet (Level 3 Abyssal Descent, 6 spins)
    ULTRA_BONUS_350X = "ULTRA_BONUS_350X"           # 350x bet (Level 5 Leviathan Awakening, 8 spins)
    MYSTERY_BUY_200X = "MYSTERY_BUY_200X"           # 200x bet (65% Standard / 35% Ultra)


# Symbol categories for quick validation & filtering
SYMBOL_CATEGORIES: Dict[SymbolType, SymbolCategory] = {
    SymbolType.LOW_10: SymbolCategory.LOW,
    SymbolType.LOW_J: SymbolCategory.LOW,
    SymbolType.LOW_Q: SymbolCategory.LOW,
    SymbolType.LOW_K: SymbolCategory.LOW,
    SymbolType.LOW_A: SymbolCategory.LOW,
    SymbolType.MID_HELMET: SymbolCategory.MID,
    SymbolType.MID_COMPASS: SymbolCategory.MID,
    SymbolType.HIGH_VIPER: SymbolCategory.HIGH,
    SymbolType.HIGH_ANGLER: SymbolCategory.HIGH,
    SymbolType.HIGH_SQUID: SymbolCategory.HIGH,
    SymbolType.HIGH_LEVIATHAN: SymbolCategory.APEX,
    SymbolType.WILD_MAW: SymbolCategory.WILD,
    SymbolType.PEARL_TOKEN: SymbolCategory.SPECIAL,
    SymbolType.DEAD_SEDIMENT: SymbolCategory.SPECIAL,
}


# Paytable expressed as multiplier of total base bet PER WAY for 3, 4, 5, and 6 consecutive matching reels
# (Reels 1-5 in base, Reels 1-6 in Ultra Bonus 6x5 mode).
#
# Calibration (docs/math_calibration.md): the shape below is a 1 : 0.6 : 0.4 : 0.3 : 0.16 : 0.12 pyramid
# (Leviathan 5-of-a-kind = 0.135x per way) scaled so that an 8-spin Ultra round returns ~336x bet.
# Values look small because ways multiply: a 5x5 screen offers up to 3,125 ways and a 6x5 screen 15,625,
# and the 2x2 Maelstrom / Leviathan wild multipliers and Hydrothermal Vents compound per column.
# Low runes pay from 4 reels only (3-of-a-kind = 0.0): this is what keeps the base hit rate below 50%
# on a 5-row ways grid; a 3-reel low pay pushes it above 75%.
# 2026-12-19: every value x0.93 when the Lure went in (config/features.py D): its lights multiply wins in every mode,
# and that share of the return was taken out of the table (docs/math_calibration.md, "The Lure").
# ...and x0.985 the same day, after 6M-round readings put base and xBet 2-3 points over target (they already were
# before the Lure: 98.4 / 97.4 on the previous commit); total since the morning x0.916.
# ...and x0.98 with the Feeding v2 (the Hunger), base and Ultra were ~2 points over: total since the morning x0.898.
SYMBOL_PAYTABLE: Dict[SymbolType, Dict[int, float]] = {
    SymbolType.HIGH_LEVIATHAN: {3: 0.01212, 4: 0.036358, 5: 0.121194, 6: 0.242386},
    SymbolType.HIGH_SQUID:     {3: 0.007272, 4: 0.019391, 5: 0.060596, 6: 0.121194},
    SymbolType.HIGH_ANGLER:    {3: 0.004848, 4: 0.01212, 5: 0.036358, 6: 0.072716},
    SymbolType.HIGH_VIPER:     {3: 0.003636, 4: 0.009695, 5: 0.024238, 6: 0.048478},
    SymbolType.MID_COMPASS:    {3: 0.001939, 4: 0.004848, 5: 0.01212, 6: 0.024238},
    SymbolType.MID_HELMET:     {3: 0.001454, 4: 0.003636, 5: 0.009695, 6: 0.019391},
    SymbolType.LOW_A:          {3: 0.0, 4: 0.002424, 5: 0.007272, 6: 0.014543},
    SymbolType.LOW_K:          {3: 0.0, 4: 0.001939, 5: 0.00606, 6: 0.01212},
    SymbolType.LOW_Q:          {3: 0.0, 4: 0.001454, 5: 0.004848, 6: 0.009695},
    SymbolType.LOW_J:          {3: 0.0, 4: 0.001212, 5: 0.003636, 6: 0.007272},
    SymbolType.LOW_10:         {3: 0.0, 4: 0.000969, 5: 0.002909, 6: 0.00606},
}


# Pressure points awarded to Depth Gauge when symbols are burned in cascades
# NOTE: Low-paying symbols award 0 points (cash only), protecting base-game payouts!
SYMBOL_PRESSURE_POINTS: Dict[SymbolType, int] = {
    SymbolType.LOW_10: 0,
    SymbolType.LOW_J: 0,
    SymbolType.LOW_Q: 0,
    SymbolType.LOW_K: 0,
    SymbolType.LOW_A: 0,
    SymbolType.MID_HELMET: 1,
    SymbolType.MID_COMPASS: 1,
    SymbolType.HIGH_VIPER: 2,
    SymbolType.HIGH_ANGLER: 2,
    SymbolType.HIGH_SQUID: 2,
    SymbolType.HIGH_LEVIATHAN: 3,
    SymbolType.WILD_MAW: 5,
    SymbolType.PEARL_TOKEN: 0,
    SymbolType.DEAD_SEDIMENT: 0,
}


# Thresholds of accumulated pressure points required to breach each depth level.
# Calibrated with the pressure package on (docs/math_calibration.md, "Pressure package calibration"): the base game
# descends naturally to Level 1 on ~0.9% of rounds, Level 3 ~0.8%, Level 4 ~0.08% (every win inside a descent is
# multiplied by the depth, so the descents are rarer and larger than before the package), and a bought Standard
# Bonus (starting at Level 3 with 6 spins) reaches Level 4 ~49% and Level 5 ~2% of the time.
# Points carry across all free spins of one round.
DEPTH_LEVEL_THRESHOLDS: Dict[DepthLevel, int] = {
    DepthLevel.LEVEL_0_SUNLIGHT: 0,
    DepthLevel.LEVEL_1_TWILIGHT: 6,
    DepthLevel.LEVEL_2_MIDNIGHT: 13,
    DepthLevel.LEVEL_3_ABYSS: 26,      # Unlocks Abyssal Descent (Standard Bonus Milestone)
    DepthLevel.LEVEL_4_HADAL: 52,      # 126 until 2026-12-25: with fewer, stronger wins nobody reached it
    DepthLevel.LEVEL_5_CORE: 100,      # Unlocks Leviathan Awakening (Ultra Bonus Milestone)
}


# Rich metadata for UI, rendering, audio cues, and state machine transitions
DEPTH_METADATA: Dict[DepthLevel, Dict[str, Any]] = {
    DepthLevel.LEVEL_0_SUNLIGHT: {
        "name": "Sunlight Zone",
        "depth_meters": 0,
        "color_theme": "#1B3B5F",
        "ambient_lighting": 1.0,
        "creature_footprint": (0, 0),
        "purged_symbols": [],
        "spins_awarded_natural": 0,
        "audio_cue": "AMBIENT_SURFACE_WATERS",
        "description": "Clear shallow waters. All 11 symbols active on 5x5 grid."
    },
    DepthLevel.LEVEL_1_TWILIGHT: {
        "name": "Twilight Zone",
        "depth_meters": 500,
        "color_theme": "#0A2239",
        "ambient_lighting": 0.8,
        "creature_footprint": (1, 1),
        "purged_symbols": [SymbolType.LOW_10],
        "spins_awarded_natural": 2,
        "audio_cue": "CREAKING_HULL_TWILIGHT",
        "description": "Low 10 removed. 1x1 Lurker Maw attacks on stall to eat lows and transmute to mid equipment (+2 spins)."
    },
    DepthLevel.LEVEL_2_MIDNIGHT: {
        "name": "Midnight Zone",
        "depth_meters": 2000,
        "color_theme": "#04101E",
        "ambient_lighting": 0.6,
        "creature_footprint": (2, 1),
        "purged_symbols": [SymbolType.LOW_10, SymbolType.LOW_J],
        "spins_awarded_natural": 2,
        "audio_cue": "DEEP_SUB_BASS_PULSE",
        "description": "Low J removed. 2x1 Tentacle Stalker eats mid equipment and transmutes to high predators (+2 spins)."
    },
    DepthLevel.LEVEL_3_ABYSS: {
        "name": "The Abyssal Plains",
        "depth_meters": 5000,
        "color_theme": "#020810",
        "ambient_lighting": 0.4,
        "creature_footprint": (2, 2),
        "purged_symbols": [SymbolType.LOW_10, SymbolType.LOW_J, SymbolType.LOW_Q],
        "spins_awarded_natural": 2,
        "spins_awarded_buy": 6,
        "audio_cue": "VENT_ERUPTION_WARNING",
        "description": "Low Q removed. Standard Bonus Milestone: 2x2 Maelstrom Wild with multipliers + Hydrothermal Vents erupt under reels 2, 3, 4!"
    },
    DepthLevel.LEVEL_4_HADAL: {
        "name": "Hadal Trench",
        "depth_meters": 8000,
        "color_theme": "#1A050B",
        "ambient_lighting": 0.3,
        "creature_footprint": (3, 3),
        "purged_symbols": [SymbolType.LOW_10, SymbolType.LOW_J, SymbolType.LOW_Q, SymbolType.LOW_K],
        "spins_awarded_natural": 2,
        "audio_cue": "EMERGENCY_ALARM_RED",
        "description": "Low K removed. 3x3 Eldritch Tentacles zone triggers xSplit on passing wins, doubling ways."
    },
    DepthLevel.LEVEL_5_CORE: {
        "name": "The Leviathan's Core",
        "depth_meters": 11000,
        "color_theme": "#2A0008",
        "ambient_lighting": 0.2,
        "creature_footprint": (2, 2),
        "purged_symbols": [SymbolType.LOW_10, SymbolType.LOW_J, SymbolType.LOW_Q, SymbolType.LOW_K, SymbolType.LOW_A],
        "spins_awarded_natural": 4,
        "spins_awarded_buy": 8,
        "audio_cue": "LEVIATHAN_ROAR_SHATTER",
        "description": "ULTRA BONUS: Viewport breaks! 6x5 grid (15,625 ways), 100% low runes purged, 2x multiplier doubling, Persistent Sticky Roaming Leviathan Wild."
    },
}
