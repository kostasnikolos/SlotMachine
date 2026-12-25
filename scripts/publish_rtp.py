"""publish_rtp.py - copy the measured RTP and hit rate per mode to where the game's rules panel reads them.
    python scripts/math_check.py --full --json artifacts/math_gate_full.json && python scripts/rtp_sections.py 4 && python scripts/publish_rtp.py
The numbers are the long reading's (rtp_sections.py: independent seeds, far more rounds than the gate); the gate must have passed."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
g = json.loads((ROOT / "artifacts/math_gate_full.json").read_text())
if not (g["full"] and g["passed"]):
    sys.exit("the last gate is not a passing full run: nothing published")
s = json.loads((ROOT / "artifacts/rtp_sections.json").read_text())
out = {m: {"rtp": round(v["rtp"], 2), "se": round(v["se"], 2), "hit": round(v["hit"], 1), "rounds": v["rounds"]} for m, v in s.items()}
(ROOT / "slot_engine/config/measured_rtp.json").write_text(json.dumps(out, indent=2) + "\n")
print(out)
