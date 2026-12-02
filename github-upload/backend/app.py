"""
app.py - Flask backend (REST API) for the Smart Building Digital Twin.

Run it with:   python app.py
It serves JSON on http://localhost:5001.

The twin is driven by REAL historical measurements from the UCI Occupancy
Detection dataset (data/occupancy/*.txt), replayed record by record like a
live feed. See dataset_loader.py and digital_twin.py.

Every response uses the same JSON shape:
    success:  {"success": true,  "data": {...}}
    failure:  {"success": false, "error": {"code": "...", "message": "..."}}
"""

import os
import sys
from datetime import datetime

from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from dataset_loader import DatasetError, load_dataset
from digital_twin import (
    ANOMALY_WINDOW,
    ANOMALY_Z_THRESHOLD,
    BASE_LOAD_KW,
    OCCUPIED_LOAD_KW,
    ROOM_SOURCES,
    DigitalTwin,
    PlaybackLoop,
)
from simulator import ROOMS, THRESHOLD_MAX_C, THRESHOLD_MIN_C

MAX_STEPS_PER_REQUEST = 500    # limit for POST /api/simulation/step
MAX_HISTORY_LIMIT = 1000
DATA_SOURCE = "uci_dataset"


def ok(data, status=200):
    return jsonify({"success": True, "data": data}), status


def fail(code, message, status):
    return jsonify({"success": False, "error": {"code": code, "message": message}}), status


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def summarize(rooms):
    """Building summary computed only from the real readings on screen."""
    count = len(rooms)
    return {
        "average_temperature_c": round(sum(r["temperature_c"] for r in rooms) / count, 2),
        "average_humidity_pct": round(sum(r["humidity_pct"] for r in rooms) / count, 2),
        "average_co2_ppm": round(sum(r["co2_ppm"] for r in rooms) / count, 1),
        "rooms_occupied": sum(1 for r in rooms if r["occupied"]),
        "room_count": count,
        "total_energy_kwh": round(sum(r["energy_kwh"] for r in rooms), 4),
        "rooms_with_hvac_on": sum(1 for r in rooms if r["hvac_status"] == "ON"),
    }


def create_app(dataset_dir=None, start_background=False, **_legacy_kwargs):
    """Build the Flask app. The dataset is read ONCE here, not per request.

    Tests call create_app() with no background thread so playback only moves
    when they ask it to. Raises DatasetError if the dataset files are missing.
    """
    app = Flask(__name__)

    allowed_origins = os.environ.get(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

    dataset = load_dataset(dataset_dir)
    twin = DigitalTwin(dataset)
    loop = PlaybackLoop(twin)
    app.config["TWIN"] = twin
    app.config["PLAYBACK_LOOP"] = loop
    if start_background:
        twin.play()
        loop.start()

    def rooms_payload():
        rooms = twin.latest()
        return {
            "rooms": rooms,
            "summary": summarize(rooms),
            "temperature_threshold_c": twin.threshold_c,
            "last_updated": max(r["timestamp"] for r in rooms),
            "playback": twin.status(),
            "data_source": DATA_SOURCE,
        }

    def config_payload():
        return {
            "config": {
                "temperature_threshold_c": twin.threshold_c,
                "playback_speed": twin.speed,
                "energy_assumptions": {
                    "base_load_kw": BASE_LOAD_KW,
                    "occupied_load_kw": OCCUPIED_LOAD_KW,
                    "hvac_power_kw": {r["id"]: r["hvac_power_kw"] for r in ROOMS},
                    "minutes_per_record": 1,
                },
                "anomaly_detection": {"window_records": ANOMALY_WINDOW, "z_threshold": ANOMALY_Z_THRESHOLD},
            },
            "rooms": [
                {"id": r["id"], "name": r["name"], "source_file": ROOM_SOURCES[r["id"]]} for r in ROOMS
            ],
            "data_source": DATA_SOURCE,
        }

    # ------------------------------------------------------------------
    # Endpoints
    # ------------------------------------------------------------------

    @app.get("/api/health")
    def health():
        return ok({
            "status": "ok",
            "service": "smart-building-digital-twin",
            "data_source": DATA_SOURCE,
            "dataset_records": twin.info["total_records"],
            "server_time": datetime.now().isoformat(timespec="seconds"),
        })

    @app.get("/api/rooms")
    def get_rooms():
        return ok(rooms_payload())

    @app.get("/api/history")
    def get_history():
        limit_text = request.args.get("limit", "60")
        try:
            limit = int(limit_text)
        except ValueError:
            return fail("INVALID_LIMIT", "limit must be a whole number.", 400)
        if not 1 <= limit <= MAX_HISTORY_LIMIT:
            return fail("INVALID_LIMIT", f"limit must be between 1 and {MAX_HISTORY_LIMIT}.", 400)

        room_id = request.args.get("room_id")
        if room_id and room_id not in ROOM_SOURCES:
            return fail("UNKNOWN_ROOM", f"Unknown room_id '{room_id}'.", 404)

        history = twin.history(limit=limit, room_id=room_id)
        history["count"] = len(history["readings"])
        history["data_source"] = DATA_SOURCE
        return ok(history)

    @app.post("/api/simulation/step")
    def simulation_step():
        """Advance the playback by N dataset records (default 1). Kept for compatibility."""
        steps = 1
        if request.data:
            body = request.get_json(silent=True)
            if not isinstance(body, dict):
                return fail("INVALID_JSON", "Body must be a JSON object.", 400)
            steps = body.get("steps", 1)
            if isinstance(steps, bool) or not isinstance(steps, int):
                return fail("INVALID_STEPS", "steps must be a whole number.", 400)
            if not 1 <= steps <= MAX_STEPS_PER_REQUEST:
                return fail("INVALID_STEPS", f"steps must be between 1 and {MAX_STEPS_PER_REQUEST}.", 400)
        twin.advance(steps)
        payload = rooms_payload()
        payload["steps_run"] = steps
        return ok(payload, 201)

    @app.get("/api/config")
    def get_config():
        return ok(config_payload())

    @app.put("/api/config")
    def update_config():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not body:
            return fail("INVALID_JSON", "Body must be a non-empty JSON object.", 400)
        allowed = {"temperature_threshold_c", "playback_speed"}
        unknown = set(body) - allowed
        if unknown:
            return fail(
                "INVALID_CONFIG",
                f"Unknown or read-only setting(s): {', '.join(sorted(unknown))}. "
                f"Allowed: {', '.join(sorted(allowed))}.",
                400,
            )
        if "temperature_threshold_c" in body:
            value = body["temperature_threshold_c"]
            if not _is_number(value):
                return fail("INVALID_CONFIG", "temperature_threshold_c must be a number.", 400)
            if not THRESHOLD_MIN_C <= value <= THRESHOLD_MAX_C:
                return fail(
                    "INVALID_CONFIG",
                    f"temperature_threshold_c must be between {THRESHOLD_MIN_C} and {THRESHOLD_MAX_C}.",
                    400,
                )
        if "playback_speed" in body:
            try:
                twin.set_speed(body["playback_speed"])
            except ValueError as error:
                return fail("INVALID_CONFIG", str(error), 400)
        if "temperature_threshold_c" in body:
            twin.set_threshold(body["temperature_threshold_c"])
        return ok(config_payload())

    @app.get("/api/dataset/info")
    def dataset_info():
        info = dict(twin.info)
        info["room_mapping"] = {
            r["id"]: {"room_name": r["name"], "source_file": ROOM_SOURCES[r["id"]]} for r in ROOMS
        }
        info["note"] = (
            "All three files were recorded in the same office room on different dates. "
            "Each dashboard room replays one file."
        )
        return ok(info)

    @app.get("/api/playback")
    def playback_status():
        return ok(twin.status())

    @app.post("/api/playback/<action>")
    def playback_action(action):
        if action == "play":
            twin.play()
            loop.start()  # does nothing if the loop is already running
        elif action == "pause":
            twin.pause()
        elif action == "reset":
            twin.reset()
        else:
            return fail("UNKNOWN_ACTION", "action must be play, pause or reset.", 404)
        return ok(twin.status())

    @app.get("/api/anomalies")
    def get_anomalies():
        return ok(twin.anomalies())

    # ------------------------------------------------------------------
    # Error handlers: always answer with JSON, never an HTML error page
    # ------------------------------------------------------------------

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return fail(error.name.upper().replace(" ", "_"), error.description, error.code)

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        print(f"[server] unexpected error: {error}")
        return fail("INTERNAL_ERROR", "Something went wrong on the server.", 500)

    return app


if __name__ == "__main__":
    try:
        application = create_app(start_background=True)
    except DatasetError as error:
        print(f"[dataset] {error}")
        print("Put datatraining.txt, datatest.txt and datatest2.txt in data/occupancy/ "
              "(or set the DATASET_DIR environment variable) and start again.")
        sys.exit(1)
    info = application.config["TWIN"].info
    print(f"[dataset] loaded {info['total_records']} records "
          f"({info['invalid_rows']} invalid, {info['duplicate_rows']} duplicates) from {info['directory']}")
    # use_reloader=False => only ONE playback loop ever runs.
    application.run(host="127.0.0.1", port=5001, debug=False, use_reloader=False)
