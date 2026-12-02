"""
dataset_loader.py - Reads the UCI Occupancy Detection dataset.

Source: https://archive.ics.uci.edu/dataset/357/occupancy+detection

The dataset contains REAL historical measurements recorded in ONE office room
in February 2015 (about one reading per minute). It is split into three files,
which are three separate recording sessions:

    datatest.txt      2015-02-02 .. 2015-02-04    2,665 records
    datatraining.txt  2015-02-04 .. 2015-02-10    8,143 records
    datatest2.txt     2015-02-11 .. 2015-02-18    9,752 records

File format quirk: the header lists 7 column names, but every data row has 8
values, because the first value is a row number. Some files quote the date and
some do not. Both cases are handled.

The original files are only READ, never modified.

Validation policy
  * A row with the wrong number of values, an unreadable timestamp, a
    non-numeric measurement or an Occupancy value other than 0/1 is NOT
    silently dropped: it is counted and reported in `invalid_rows`.
  * Duplicate timestamps inside one file: the first record is kept and the
    others are counted in `duplicate_rows`. (The current files have none.)
  * Records of each file are sorted by timestamp.
"""

import csv
import os
from datetime import datetime
from pathlib import Path

DEFAULT_DATASET_DIR = Path(__file__).resolve().parent.parent / "data" / "occupancy"

# The folder can be changed without editing code:  DATASET_DIR=/some/folder python app.py
DATASET_DIR_ENV = "DATASET_DIR"

DATASET_FILES = ["datatest.txt", "datatraining.txt", "datatest2.txt"]

REQUIRED_COLUMNS = ["date", "Temperature", "Humidity", "Light", "CO2", "HumidityRatio", "Occupancy"]

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"

MAX_REPORTED_ERRORS = 20  # per file, to keep the API response small


class DatasetError(Exception):
    """Raised when a dataset file is missing or has the wrong structure."""


def dataset_dir():
    return Path(os.environ.get(DATASET_DIR_ENV) or DEFAULT_DATASET_DIR)


def _parse_row(values, column_index, source_file, line_number):
    """Turn one CSV row into a record dict. Raises ValueError with a reason."""
    timestamp = datetime.strptime(values[column_index["date"]].strip(), TIMESTAMP_FORMAT)

    def number(name):
        return float(values[column_index[name]])

    occupancy_text = values[column_index["Occupancy"]].strip()
    if occupancy_text not in ("0", "1"):
        raise ValueError(f"Occupancy must be 0 or 1, got '{occupancy_text}'")

    return {
        "timestamp": timestamp.isoformat(timespec="seconds"),
        "temperature_c": number("Temperature"),
        "humidity_pct": number("Humidity"),
        "light_lux": number("Light"),
        "co2_ppm": number("CO2"),
        "humidity_ratio": number("HumidityRatio"),
        "occupied": occupancy_text == "1",
        "source_file": source_file,
        "source_line": line_number,
    }


def load_file(path):
    """Read one dataset file.

    Returns (records, report). Raises DatasetError if the file is missing or
    the required columns are absent.
    """
    path = Path(path)
    if not path.is_file():
        raise DatasetError(f"Dataset file not found: {path}")

    with path.open("r", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))

    if not rows:
        raise DatasetError(f"Dataset file is empty: {path.name}")

    header = [name.strip() for name in rows[0]]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise DatasetError(f"{path.name} is missing required column(s): {', '.join(missing)}")

    records, invalid, duplicates, seen = [], [], 0, set()
    for line_number, values in enumerate(rows[1:], start=2):
        if not values or all(v.strip() == "" for v in values):
            continue  # blank line
        # Rows carry a leading row number that the header does not name.
        offset = len(values) - len(header)
        if offset not in (0, 1):
            invalid.append({"line": line_number, "reason": f"expected {len(header)} or {len(header) + 1} values, got {len(values)}"})
            continue
        column_index = {name: i + offset for i, name in enumerate(header)}
        try:
            record = _parse_row(values, column_index, path.name, line_number)
        except (ValueError, IndexError) as error:
            invalid.append({"line": line_number, "reason": str(error)})
            continue
        if record["timestamp"] in seen:
            duplicates += 1
            continue
        seen.add(record["timestamp"])
        records.append(record)

    records.sort(key=lambda r: r["timestamp"])

    report = {
        "file": path.name,
        "records": len(records),
        "invalid_rows": len(invalid),
        "invalid_examples": invalid[:MAX_REPORTED_ERRORS],
        "duplicate_rows": duplicates,
        "first_timestamp": records[0]["timestamp"] if records else None,
        "last_timestamp": records[-1]["timestamp"] if records else None,
        "occupied_records": sum(1 for r in records if r["occupied"]),
        "unoccupied_records": sum(1 for r in records if not r["occupied"]),
    }
    return records, report


def load_dataset(directory=None, files=None):
    """Load every dataset file once.

    Returns {"sessions": {file_name: [records]}, "info": {...summary...}}.
    """
    directory = Path(directory) if directory else dataset_dir()
    sessions, reports = {}, []
    for name in files or DATASET_FILES:
        records, report = load_file(directory / name)
        if not records:
            raise DatasetError(f"{name} contains no valid records.")
        sessions[name] = records
        reports.append(report)

    all_records = [r for recs in sessions.values() for r in recs]
    info = {
        "source": "UCI Occupancy Detection dataset (one office room, February 2015)",
        "source_url": "https://archive.ics.uci.edu/dataset/357/occupancy+detection",
        "directory": str(directory),
        "files": reports,
        "total_records": len(all_records),
        "invalid_rows": sum(r["invalid_rows"] for r in reports),
        "duplicate_rows": sum(r["duplicate_rows"] for r in reports),
        "first_timestamp": min(r["timestamp"] for r in all_records),
        "last_timestamp": max(r["timestamp"] for r in all_records),
        "occupied_records": sum(r["occupied_records"] for r in reports),
        "unoccupied_records": sum(r["unoccupied_records"] for r in reports),
    }
    return {"sessions": sessions, "info": info}
