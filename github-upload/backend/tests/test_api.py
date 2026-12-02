"""API tests using Flask's built-in test client (no real server needed)."""

import pytest

from app import create_app
from dataset_loader import DatasetError
from digital_twin import INITIAL_STEP

EXPECTED_ROOM_FIELDS = {
    "timestamp", "room_id", "room_name", "temperature_c", "humidity_pct",
    "light_lux", "co2_ppm", "humidity_ratio", "occupied", "occupancy",
    "hvac_status", "energy_kwh", "exceeds_threshold", "source_file",
    "source_line", "data_source",
}


# ---- Health ----------------------------------------------------------------

def test_health_endpoint_responds_ok(client):
    body = client.get("/api/health").get_json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["data_source"] == "uci_dataset"
    assert body["data"]["dataset_records"] == 20560


# ---- Rooms -----------------------------------------------------------------

def test_rooms_endpoint_returns_three_rooms_with_real_fields(client):
    data = client.get("/api/rooms").get_json()["data"]
    rooms = data["rooms"]
    assert [r["room_name"] for r in rooms] == ["Room 101", "Room 102", "Conference Room"]
    for room in rooms:
        assert set(room) == EXPECTED_ROOM_FIELDS
        assert room["data_source"] == "uci_dataset"
        assert isinstance(room["occupied"], bool)
        assert room["occupancy"] in (0, 1)
    assert data["data_source"] == "uci_dataset"
    assert "summary" in data and "playback" in data


def test_rooms_show_the_exact_dataset_record(client, dataset):
    rooms = {r["room_id"]: r for r in client.get("/api/rooms").get_json()["data"]["rooms"]}
    expected = dataset["sessions"]["datatraining.txt"][INITIAL_STEP]
    room = rooms["room-101"]
    assert room["timestamp"] == expected["timestamp"]
    assert room["temperature_c"] == round(expected["temperature_c"], 2)
    assert room["co2_ppm"] == round(expected["co2_ppm"], 1)
    assert room["occupied"] == expected["occupied"]
    assert room["source_file"] == "datatraining.txt"


def test_each_room_uses_a_different_session(client):
    rooms = client.get("/api/rooms").get_json()["data"]["rooms"]
    assert len({r["source_file"] for r in rooms}) == 3
    assert len({r["timestamp"] for r in rooms}) == 3


def test_rooms_hvac_matches_threshold_rule(client):
    data = client.get("/api/rooms").get_json()["data"]
    threshold = data["temperature_threshold_c"]
    for room in data["rooms"]:
        assert room["hvac_status"] == ("ON" if room["temperature_c"] > threshold else "OFF")
        assert room["exceeds_threshold"] == (room["temperature_c"] > threshold)


def test_summary_counts_occupied_rooms_not_people(client):
    data = client.get("/api/rooms").get_json()["data"]
    summary = data["summary"]
    assert summary["rooms_occupied"] == sum(r["occupied"] for r in data["rooms"])
    assert summary["room_count"] == 3
    assert "total_occupancy" not in summary


# ---- Step / playback ---------------------------------------------------------

def test_simulation_step_advances_to_the_next_record(client, dataset):
    response = client.post("/api/simulation/step")
    assert response.status_code == 201
    data = response.get_json()["data"]
    assert data["steps_run"] == 1
    room = next(r for r in data["rooms"] if r["room_id"] == "room-101")
    assert room["timestamp"] == dataset["sessions"]["datatraining.txt"][INITIAL_STEP + 1]["timestamp"]


def test_simulation_step_accepts_multiple_steps(client):
    before = client.get("/api/playback").get_json()["data"]["step"]
    client.post("/api/simulation/step", json={"steps": 4})
    assert client.get("/api/playback").get_json()["data"]["step"] == before + 4


def test_simulation_step_rejects_invalid_steps(client):
    for bad in (0, -1, 100000, "three", 2.5, True):
        response = client.post("/api/simulation/step", json={"steps": bad})
        assert response.status_code == 400, bad


def test_simulation_step_rejects_non_object_body(client):
    response = client.post("/api/simulation/step", data="not json", content_type="application/json")
    assert response.status_code == 400


def test_playback_play_pause_reset(client):
    status = client.post("/api/playback/play").get_json()["data"]
    assert status["playing"] is True
    status = client.post("/api/playback/pause").get_json()["data"]
    assert status["playing"] is False
    client.post("/api/simulation/step", json={"steps": 10})
    status = client.post("/api/playback/reset").get_json()["data"]
    assert status["step"] == INITIAL_STEP and status["playing"] is False


def test_playback_unknown_action_is_rejected(client):
    assert client.post("/api/playback/explode").status_code == 404


def test_playback_status_reports_progress(client):
    status = client.get("/api/playback").get_json()["data"]
    room = status["rooms"]["room-102"]
    assert room["source_file"] == "datatest.txt"
    assert room["total_records"] == 2665
    assert room["position"] == INITIAL_STEP + 1


# ---- History ---------------------------------------------------------------

def test_history_limit_is_applied(client):
    data = client.get("/api/history?limit=5").get_json()["data"]
    assert len(data["energy_series"]) == 5
    assert data["count"] == 15


def test_history_ends_at_current_record_and_is_chronological(client):
    client.post("/api/simulation/step", json={"steps": 3})
    current = client.get("/api/rooms").get_json()["data"]["rooms"]
    data = client.get("/api/history?limit=30&room_id=room-101").get_json()["data"]
    timestamps = [r["timestamp"] for r in data["readings"]]
    assert timestamps == sorted(timestamps)
    assert timestamps[-1] == current[0]["timestamp"]


def test_history_rejects_invalid_limit(client):
    for bad in ("abc", "0", "-3", "100000"):
        assert client.get(f"/api/history?limit={bad}").status_code == 400, bad


def test_history_unknown_room_returns_404(client):
    response = client.get("/api/history?room_id=nonexistent")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "UNKNOWN_ROOM"


def test_history_can_filter_by_room(client):
    data = client.get("/api/history?room_id=room-101").get_json()["data"]
    assert {r["room_id"] for r in data["readings"]} == {"room-101"}


# ---- Config ----------------------------------------------------------------

def test_get_config_returns_threshold_and_assumptions(client):
    data = client.get("/api/config").get_json()["data"]
    assert data["config"]["temperature_threshold_c"] == 22.0
    assert "energy_assumptions" in data["config"]


def test_put_config_changes_threshold_and_rooms_follow(client):
    client.put("/api/config", json={"temperature_threshold_c": 15})
    rooms = client.get("/api/rooms").get_json()["data"]["rooms"]
    assert all(r["hvac_status"] == "ON" for r in rooms)
    client.put("/api/config", json={"temperature_threshold_c": 40})
    rooms = client.get("/api/rooms").get_json()["data"]["rooms"]
    assert all(r["hvac_status"] == "OFF" for r in rooms)


def test_put_config_changes_playback_speed(client):
    client.put("/api/config", json={"playback_speed": 10})
    assert client.get("/api/playback").get_json()["data"]["speed"] == 10


def test_put_config_rejects_invalid_values(client):
    for body in (
        {"temperature_threshold_c": "hot"},
        {"temperature_threshold_c": 500},
        {"playback_speed": 3},
        {"playback_speed": True},
        {"nonsense": 1},
    ):
        response = client.put("/api/config", json=body)
        assert response.status_code == 400, body
        assert response.get_json()["error"]["code"] == "INVALID_CONFIG"


def test_put_config_rejects_non_json(client):
    assert client.put("/api/config", data="hello", content_type="text/plain").status_code == 400


# ---- Dataset info and anomalies ---------------------------------------------

def test_dataset_info(client):
    info = client.get("/api/dataset/info").get_json()["data"]
    assert info["total_records"] == 20560
    assert {f["file"]: f["records"] for f in info["files"]} == {
        "datatest.txt": 2665, "datatraining.txt": 8143, "datatest2.txt": 9752,
    }
    assert info["occupied_records"] + info["unoccupied_records"] == 20560
    assert info["room_mapping"]["conference-room"]["source_file"] == "datatest2.txt"


def test_anomalies_endpoint_shape(client):
    data = client.get("/api/anomalies").get_json()["data"]
    assert set(data) == {"current", "recent", "method"}


def test_missing_dataset_gives_a_clear_error(tmp_path):
    with pytest.raises(DatasetError, match="not found"):
        create_app(dataset_dir=tmp_path)


# ---- Errors ----------------------------------------------------------------

def test_unknown_route_returns_json_404(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.get_json()["success"] is False


def test_wrong_method_returns_json_405(client):
    response = client.post("/api/health")
    assert response.status_code == 405
    assert response.get_json()["success"] is False
