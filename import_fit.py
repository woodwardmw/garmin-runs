"""Import Garmin .FIT activities into data/runs.db.

With no arguments, reads the watch at /run/media/$USER/GARMIN.
Otherwise pass .fit/.fit.gz files, folders, or .zip files (a Garmin account
export with its nested zips, or a Strava bulk export).
"""
import getpass
import gzip
import io
import sqlite3
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import fitdecode

ROOT = Path(__file__).parent
DATA = ROOT / "data"
FIT_DIR = DATA / "fit"
DB = DATA / "runs.db"
WATCH = Path(f"/run/media/{getpass.getuser()}/GARMIN/GARMIN/ACTIVITY")
SEMICIRCLE = 180 / 2**31

SCHEMA = """
CREATE TABLE IF NOT EXISTS activities (
    id TEXT PRIMARY KEY,
    start_time TEXT NOT NULL,
    sport TEXT,
    sub_sport TEXT,
    distance_m REAL,
    elapsed_s REAL,
    timer_s REAL,
    avg_hr INTEGER,
    max_hr INTEGER,
    avg_cadence_spm REAL,
    calories INTEGER,
    ascent_m REAL,
    descent_m REAL,
    file TEXT
);
CREATE TABLE IF NOT EXISTS records (
    activity_id TEXT NOT NULL REFERENCES activities(id),
    ts TEXT NOT NULL,
    lat REAL,
    lon REAL,
    distance_m REAL,
    speed_ms REAL,
    hr INTEGER,
    cadence_spm REAL,
    altitude_m REAL
);
CREATE INDEX IF NOT EXISTS records_activity ON records(activity_id);
"""


def value(frame, *names):
    for name in names:
        if frame.has_field(name):
            v = frame.get_value(name)
            if v is not None:
                return v
    return None


def spm(cadence, fractional):
    if cadence is None:
        return None
    return round((cadence + (fractional or 0)) * 2, 1)


def parse(data):
    session = None
    records = []
    with fitdecode.FitReader(io.BytesIO(data)) as fr:
        for f in fr:
            if not isinstance(f, fitdecode.FitDataMessage):
                continue
            if f.name == "file_id" and value(f, "type") != "activity":
                return None
            if f.name == "session" and session is None:
                session = f
            elif f.name == "record":
                lat = value(f, "position_lat")
                lon = value(f, "position_long")
                records.append((
                    value(f, "timestamp").isoformat(),
                    lat * SEMICIRCLE if lat is not None else None,
                    lon * SEMICIRCLE if lon is not None else None,
                    value(f, "distance"),
                    value(f, "enhanced_speed", "speed"),
                    value(f, "heart_rate"),
                    spm(value(f, "cadence"), value(f, "fractional_cadence")),
                    value(f, "enhanced_altitude", "altitude"),
                ))
    if session is None:
        return None
    start = value(session, "start_time")
    activity = {
        "id": start.strftime("%Y-%m-%dT%H%M%SZ"),
        "start_time": start.isoformat(),
        "sport": value(session, "sport"),
        "sub_sport": value(session, "sub_sport"),
        "distance_m": value(session, "total_distance"),
        "elapsed_s": value(session, "total_elapsed_time"),
        "timer_s": value(session, "total_timer_time"),
        "avg_hr": value(session, "avg_heart_rate"),
        "max_hr": value(session, "max_heart_rate"),
        "avg_cadence_spm": spm(value(session, "avg_running_cadence", "avg_cadence"),
                               value(session, "avg_fractional_cadence")),
        "calories": value(session, "total_calories"),
        "ascent_m": value(session, "total_ascent"),
        "descent_m": value(session, "total_descent"),
    }
    return activity, records


def fit_blobs(path):
    """Yield (name, bytes) for every .fit file under path, looking inside zips."""
    name = path.name.lower()
    if path.is_dir():
        for child in sorted(path.rglob("*")):
            if child.is_file() and child.name.lower().endswith((".fit", ".fit.gz", ".zip")):
                yield from fit_blobs(child)
    elif name.endswith(".zip"):
        yield from zip_blobs(zipfile.ZipFile(path), path.name)
    elif name.endswith(".fit"):
        yield path.name, path.read_bytes()
    elif name.endswith(".fit.gz"):
        yield path.name, gzip.decompress(path.read_bytes())


def zip_blobs(zf, label):
    for name in zf.namelist():
        lower = name.lower()
        if lower.endswith(".fit"):
            yield f"{label}:{name}", zf.read(name)
        elif lower.endswith(".fit.gz"):
            yield f"{label}:{name}", gzip.decompress(zf.read(name))
        elif lower.endswith(".zip"):
            yield from zip_blobs(zipfile.ZipFile(io.BytesIO(zf.read(name))), name)


def main():
    sources = [Path(p) for p in sys.argv[1:]] or [WATCH]
    for src in sources:
        if not src.exists():
            sys.exit(f"Not found: {src} (is the watch plugged in?)")

    FIT_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB)
    db.executescript(SCHEMA)
    known = {row[0] for row in db.execute("SELECT id FROM activities")}

    added = skipped = failed = 0
    for src in sources:
        for name, data in fit_blobs(src):
            try:
                parsed = parse(data)
            except Exception as e:
                print(f"  could not read {name}: {e}")
                failed += 1
                continue
            if parsed is None:
                continue
            activity, records = parsed
            if activity["id"] in known:
                skipped += 1
                continue
            file = FIT_DIR / f"{activity['id']}_{activity['sport']}.fit"
            file.write_bytes(data)
            activity["file"] = str(file.relative_to(ROOT))
            cols = ", ".join(activity)
            db.execute(f"INSERT INTO activities ({cols}) VALUES ({', '.join('?' * len(activity))})",
                       list(activity.values()))
            db.executemany("INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           [(activity["id"], *r) for r in records])
            known.add(activity["id"])
            added += 1
            km = (activity["distance_m"] or 0) / 1000
            local = datetime.fromisoformat(activity["start_time"]).astimezone()
            print(f"  + {local:%Y-%m-%d %H:%M}  {activity['sport']:<10} {km:5.2f} km")
    db.commit()
    print(f"Imported {added} new, {skipped} already had" + (f", {failed} unreadable" if failed else ""))


if __name__ == "__main__":
    main()
