"""
digital_twin.py - The twin's state, driven by REAL recorded data.

Each room of the twin replays one recording session of the UCI Occupancy
Detection dataset (see dataset_loader.py):

    Room 101         <- datatraining.txt  (8,143 records)
    Room 102         <- datatest.txt      (2,665 records)
    Conference Room  <- datatest2.txt     (9,752 records)

All three sessions were recorded in the SAME physical office room, at
different dates. Mapping them to three rooms lets every room show genuine
measurements without copying one room's numbers into another.

What is real and what is derived
  REAL (from the dataset): timestamp, temperature, humidity, light, CO2,
                           humidity ratio, occupied yes/no.
  DERIVED (software):      HVAC status  - the project's threshold rule applied
                                          to the real temperature.
                           energy_kwh   - an ESTIMATE from assumed power figures
                                          (the dataset has no energy readings).
                           anomalies    - statistical flags (rolling z-score).

Playback: one shared "step" counter. At step s every room shows record
s % session_length of its own session, so a session that ends starts again
from its first record (its loop counter goes up). Pausing simply stops the
counter, so no record is ever skipped.
"""

import math
import threading
from collections import deque

from simulator import ROOMS, BASE_LOAD_KW, decide_hvac

ROOM_SOURCES = {
    "room-101": "datatraining.txt",
    "room-102": "datatest.txt",
    "conference-room": "datatest2.txt",
}

DEFAULT_THRESHOLD_C = 22.0       # the recorded room stays between 19 and 24.4 °C
INITIAL_STEP = 59                # start with one hour of history on screen
PLAYBACK_SPEEDS = (1, 2, 5, 10, 30)
SECONDS_PER_RECORD_AT_1X = 1.0   # 1x = one recorded minute per real second
MINUTES_PER_RECORD = 1.0         # the dataset is sampled about once a minute

# Energy ESTIMATE assumptions (not measurements).
OCCUPIED_LOAD_KW = 0.5           # assumed lights + equipment while occupied

# Anomaly detection: compare the current value with the previous hour.
ANOMALY_WINDOW = 60
ANOMALY_Z_THRESHOLD = 4.0
ANOMALY_PARAMETERS = {
    # parameter: (label, unit, minimum standard deviation used)
    "temperature_c": ("Temperature", "°C", 0.1),
    "humidity_pct": ("Humidity", "%", 0.3),
    "co2_ppm": ("CO2", "ppm", 15.0),
}
MAX_ANOMALY_LOG = 25

ROOMS_BY_ID = {r["id"]: r for r in ROOMS}


def estimate_energy_kwh(occupied, hvac_status, hvac_power_kw, minutes=MINUTES_PER_RECORD):
    """ESTIMATED energy for one record: assumed power x time."""
    power_kw = BASE_LOAD_KW
    if occupied:
        power_kw += OCCUPIED_LOAD_KW
    if hvac_status == "ON":
        power_kw += hvac_power_kw
    return round(power_kw * minutes / 60.0, 4)


def rolling_z_score(value, previous_values, min_std):
    """z = (value - mean) / std of the previous values.

    The standard deviation is never allowed below `min_std`, so a perfectly
    flat window (std = 0) cannot cause a division by zero or flag tiny
    sensor-resolution changes.
    """
    n = len(previous_values)
    if n < 2:
        return 0.0
    mean = sum(previous_values) / n
    variance = sum((v - mean) ** 2 for v in previous_values) / (n - 1)
    std = max(math.sqrt(variance), min_std)
    return (value - mean) / std


class DigitalTwin:
    def __init__(self, dataset, threshold_c=DEFAULT_THRESHOLD_C, initial_step=INITIAL_STEP):
        self.info = dataset["info"]
        self.sessions = {room_id: dataset["sessions"][file] for room_id, file in ROOM_SOURCES.items()}
        self.threshold_c = float(threshold_c)
        self.initial_step = initial_step
        self.lock = threading.RLock()
        self.step = initial_step
        self.playing = False
        self.speed = 1
        self.anomaly_log = deque(maxlen=MAX_ANOMALY_LOG)

    # ------------------------------------------------------------------ data

    def _record(self, room_id, step):
        session = self.sessions[room_id]
        return session[step % len(session)]

    def reading(self, room_id, step=None):
        """The room's reading at a playback step, with derived fields added."""
        with self.lock:
            step = self.step if step is None else step
            record = self._record(room_id, step)
            room = ROOMS_BY_ID[room_id]
            hvac = decide_hvac(record["temperature_c"], self.threshold_c)
            return {
                "room_id": room_id,
                "room_name": room["name"],
                "timestamp": record["timestamp"],
                "temperature_c": round(record["temperature_c"], 2),
                "humidity_pct": round(record["humidity_pct"], 2),
                "light_lux": round(record["light_lux"], 1),
                "co2_ppm": round(record["co2_ppm"], 1),
                "humidity_ratio": record["humidity_ratio"],
                "occupied": record["occupied"],
                "occupancy": 1 if record["occupied"] else 0,  # binary flag, NOT a head count
                "hvac_status": hvac,
                "energy_kwh": estimate_energy_kwh(record["occupied"], hvac, room["hvac_power_kw"]),
                "exceeds_threshold": record["temperature_c"] > self.threshold_c,
                "source_file": record["source_file"],
                "source_line": record["source_line"],
                "data_source": "uci_dataset",
            }

    def latest(self):
        return [self.reading(r["id"]) for r in ROOMS]

    def history(self, limit=60, room_id=None):
        """The last `limit` playback steps (oldest first), up to the current step."""
        with self.lock:
            last = self.step
            steps = list(range(max(0, last - limit + 1), last + 1))
            room_ids = [room_id] if room_id else [r["id"] for r in ROOMS]
            readings = [self.reading(rid, s) for s in steps for rid in room_ids]

        series = []
        for i, s in enumerate(steps):
            chunk = readings[i * len(room_ids):(i + 1) * len(room_ids)]
            series.append({
                "step": s,
                "timestamps": {r["room_id"]: r["timestamp"] for r in chunk},
                "total_energy_kwh": round(sum(r["energy_kwh"] for r in chunk), 4),
                "by_room": {r["room_id"]: r["energy_kwh"] for r in chunk},
            })
        return {"readings": readings, "energy_series": series}

    # ------------------------------------------------------------- anomalies

    def anomalies_at(self, step):
        """Statistical anomaly flags for every room at one step."""
        found = []
        for room in ROOMS:
            session = self.sessions[room["id"]]
            index = step % len(session)
            if index < 2:
                continue  # not enough earlier data in this session
            window = session[max(0, index - ANOMALY_WINDOW):index]
            current = session[index]
            for key, (label, unit, min_std) in ANOMALY_PARAMETERS.items():
                z = rolling_z_score(current[key], [r[key] for r in window], min_std)
                if abs(z) >= ANOMALY_Z_THRESHOLD:
                    found.append({
                        "room_id": room["id"],
                        "room_name": room["name"],
                        "parameter": key,
                        "label": label,
                        "unit": unit,
                        "value": round(current[key], 2),
                        "z_score": round(z, 2),
                        "direction": "above" if z > 0 else "below",
                        "timestamp": current["timestamp"],
                        "step": step,
                    })
        return found

    def anomalies(self):
        with self.lock:
            return {
                "current": self.anomalies_at(self.step),
                "recent": list(reversed(self.anomaly_log)),
                "method": (
                    f"Rolling z-score: value compared with the previous {ANOMALY_WINDOW} records "
                    f"of the same session; flagged when |z| >= {ANOMALY_Z_THRESHOLD}."
                ),
            }

    # -------------------------------------------------------------- playback

    def advance(self, records=1):
        with self.lock:
            for _ in range(records):
                self.step += 1
                self.anomaly_log.extend(self.anomalies_at(self.step))
            return self.step

    def play(self):
        with self.lock:
            self.playing = True

    def pause(self):
        with self.lock:
            self.playing = False

    def reset(self):
        with self.lock:
            self.playing = False
            self.step = self.initial_step
            self.anomaly_log.clear()

    def set_speed(self, speed):
        if isinstance(speed, bool) or speed not in PLAYBACK_SPEEDS:
            raise ValueError(f"speed must be one of {', '.join(map(str, PLAYBACK_SPEEDS))}.")
        with self.lock:
            self.speed = speed

    def set_threshold(self, value):
        with self.lock:
            self.threshold_c = float(value)

    def seconds_until_next_record(self):
        with self.lock:
            return SECONDS_PER_RECORD_AT_1X / self.speed

    def status(self):
        with self.lock:
            rooms = {}
            for room in ROOMS:
                n = len(self.sessions[room["id"]])
                rooms[room["id"]] = {
                    "source_file": ROOM_SOURCES[room["id"]],
                    "position": self.step % n + 1,
                    "total_records": n,
                    "loop": self.step // n + 1,
                    "progress_pct": round((self.step % n + 1) / n * 100, 1),
                }
            return {
                "playing": self.playing,
                "speed": self.speed,
                "available_speeds": list(PLAYBACK_SPEEDS),
                "step": self.step,
                "rooms": rooms,
            }


class PlaybackLoop:
    """One background thread that advances the twin while it is playing."""

    def __init__(self, twin):
        self._twin = twin
        self._stop_event = threading.Event()
        self._thread = None
        self._started = False

    def start(self):
        if self._started:
            return
        self._started = True
        self._thread = threading.Thread(target=self._loop, name="playback", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()

    def _loop(self):
        while not self._stop_event.wait(self._twin.seconds_until_next_record()):
            try:
                if self._twin.playing:
                    self._twin.advance(1)
            except Exception as error:  # keep the loop alive whatever happens
                print(f"[playback] step failed: {error}")
