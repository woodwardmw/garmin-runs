"""Build dashboard.html from data/runs.db."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
DB = ROOT / "data" / "runs.db"
TEMPLATE = ROOT / "dashboard_template.html"
OUT = ROOT / "dashboard.html"
DEFAULT_UNIT = "mi"


def main():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    runs = [dict(r) for r in db.execute(
        "SELECT * FROM activities WHERE sport = 'running' ORDER BY start_time")]
    for run in runs:
        start = datetime.fromisoformat(run["start_time"])
        rows = db.execute(
            "SELECT ts, lat, lon, distance_m, hr, altitude_m FROM records "
            "WHERE activity_id = ? AND distance_m IS NOT NULL ORDER BY ts", (run["id"],)).fetchall()
        run["track"] = {
            "t": [round((datetime.fromisoformat(r["ts"]) - start).total_seconds(), 1) for r in rows],
            "lat": [round(r["lat"], 6) if r["lat"] is not None else None for r in rows],
            "lon": [round(r["lon"], 6) if r["lon"] is not None else None for r in rows],
            "d": [round(r["distance_m"], 1) for r in rows],
            "hr": [r["hr"] for r in rows],
            "alt": [round(r["altitude_m"], 1) if r["altitude_m"] is not None else None for r in rows],
        }
    data = {
        "runs": runs,
        "defaultUnit": DEFAULT_UNIT,
        "built": datetime.now(timezone.utc).isoformat(),
    }
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    OUT.write_text(TEMPLATE.read_text().replace("__DATA__", payload))
    print(f"Wrote {OUT.relative_to(ROOT)} with {len(runs)} runs")


if __name__ == "__main__":
    main()
