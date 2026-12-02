"""Dataset loading, playback and anomaly-detection tests."""

import pytest

from dataset_loader import DatasetError, load_file
from digital_twin import (
    INITIAL_STEP,
    DigitalTwin,
    PlaybackLoop,
    estimate_energy_kwh,
    rolling_z_score,
)

HEADER = '"date","Temperature","Humidity","Light","CO2","HumidityRatio","Occupancy"\n'


def write(tmp_path, body, header=HEADER, name="sample.txt"):
    path = tmp_path / name
    path.write_text(header + body)
    return path


# ---- Loading the real files -------------------------------------------------

def test_all_three_files_load_with_expected_counts(dataset):
    counts = {f["file"]: f["records"] for f in dataset["info"]["files"]}
    assert counts == {"datatest.txt": 2665, "datatraining.txt": 8143, "datatest2.txt": 9752}
    assert dataset["info"]["total_records"] == 20560
    assert dataset["info"]["invalid_rows"] == 0
    assert dataset["info"]["first_timestamp"] == "2015-02-02T14:19:00"
    assert dataset["info"]["last_timestamp"] == "2015-02-18T09:19:00"


def test_records_are_chronological_and_traceable(dataset):
    for name, records in dataset["sessions"].items():
        timestamps = [r["timestamp"] for r in records]
        assert timestamps == sorted(timestamps)
        assert all(r["source_file"] == name for r in records)


def test_first_training_record_matches_the_file(dataset):
    first = dataset["sessions"]["datatraining.txt"][0]
    assert first["timestamp"] == "2015-02-04T17:51:00"
    assert first["temperature_c"] == 23.18
    assert first["co2_ppm"] == 721.25
    assert first["occupied"] is True


def test_occupancy_is_binary(dataset):
    for records in dataset["sessions"].values():
        assert {r["occupied"] for r in records} <= {True, False}


# ---- Validation on small sample files ---------------------------------------

def test_quoted_and_unquoted_dates_both_parse(tmp_path):
    path = write(tmp_path,
                 '"1","2015-02-04 17:51:00",23.18,27.27,426,721.25,0.0047,1\n'
                 '"2",2015-02-04 17:52:00,23.15,27.26,429,714,0.0047,0\n')
    records, report = load_file(path)
    assert [r["timestamp"] for r in records] == ["2015-02-04T17:51:00", "2015-02-04T17:52:00"]
    assert report["invalid_rows"] == 0


def test_bad_rows_are_reported_not_hidden(tmp_path):
    path = write(tmp_path,
                 '"1","2015-02-04 17:51:00",23.18,27.27,426,721.25,0.0047,1\n'
                 '"2","not a date",23.15,27.26,429,714,0.0047,0\n'
                 '"3","2015-02-04 17:53:00",abc,27.26,429,714,0.0047,0\n'
                 '"4","2015-02-04 17:54:00",23.1,27.26,429,714,0.0047,2\n'
                 '"5","2015-02-04 17:55:00",23.1\n')
    records, report = load_file(path)
    assert len(records) == 1
    assert report["invalid_rows"] == 4
    assert {e["line"] for e in report["invalid_examples"]} == {3, 4, 5, 6}


def test_duplicate_timestamps_keep_first_and_are_counted(tmp_path):
    path = write(tmp_path,
                 '"1","2015-02-04 17:51:00",23.18,27.27,426,721.25,0.0047,1\n'
                 '"2","2015-02-04 17:51:00",99,27.26,429,714,0.0047,0\n')
    records, report = load_file(path)
    assert len(records) == 1 and records[0]["temperature_c"] == 23.18
    assert report["duplicate_rows"] == 1


def test_unsorted_file_is_sorted(tmp_path):
    path = write(tmp_path,
                 '"1","2015-02-04 18:00:00",23,27,426,721,0.0047,1\n'
                 '"2","2015-02-04 17:00:00",22,27,429,714,0.0047,0\n')
    records, _ = load_file(path)
    assert records[0]["timestamp"] == "2015-02-04T17:00:00"


def test_missing_column_is_rejected(tmp_path):
    path = write(tmp_path, '"1","2015-02-04 17:51:00",23,27,426,721,0.0047\n',
                 header='"date","Temperature","Humidity","Light","CO2","HumidityRatio"\n')
    with pytest.raises(DatasetError, match="Occupancy"):
        load_file(path)


def test_missing_file_is_rejected(tmp_path):
    with pytest.raises(DatasetError, match="not found"):
        load_file(tmp_path / "nope.txt")


# ---- Playback ----------------------------------------------------------------

def test_playback_never_skips_records(dataset):
    twin = DigitalTwin(dataset)
    session = dataset["sessions"]["datatraining.txt"]
    seen = [twin.reading("room-101")["timestamp"]]
    for _ in range(50):
        twin.advance(1)
        seen.append(twin.reading("room-101")["timestamp"])
    expected = [r["timestamp"] for r in session[INITIAL_STEP:INITIAL_STEP + 51]]
    assert seen == expected


def test_pause_stops_the_position(dataset):
    twin = DigitalTwin(dataset)
    twin.play()
    twin.pause()
    step = twin.step
    assert twin.playing is False
    assert twin.status()["step"] == step


def test_session_loops_back_to_its_first_record(dataset):
    twin = DigitalTwin(dataset, initial_step=2664)   # last record of datatest.txt
    assert twin.status()["rooms"]["room-102"]["position"] == 2665
    twin.advance(1)
    status = twin.status()["rooms"]["room-102"]
    assert status["position"] == 1 and status["loop"] == 2
    assert twin.reading("room-102")["timestamp"] == dataset["sessions"]["datatest.txt"][0]["timestamp"]


def test_invalid_speed_is_rejected(dataset):
    twin = DigitalTwin(dataset)
    with pytest.raises(ValueError):
        twin.set_speed(7)
    twin.set_speed(30)
    assert twin.seconds_until_next_record() == pytest.approx(1 / 30)


def test_playback_loop_only_starts_once(dataset):
    loop = PlaybackLoop(DigitalTwin(dataset))
    loop.start()
    first = loop._thread
    loop.start()
    assert loop._thread is first
    loop.stop()


# ---- Derived values -----------------------------------------------------------

def test_energy_estimate_uses_stated_assumptions():
    # 0.3 kW base + 0.5 kW occupied + 2.0 kW HVAC, for one minute
    assert estimate_energy_kwh(True, "ON", 2.0) == pytest.approx(2.8 / 60, abs=1e-4)
    assert estimate_energy_kwh(False, "OFF", 2.0) == pytest.approx(0.3 / 60, abs=1e-4)


def test_z_score_handles_flat_window_safely():
    assert rolling_z_score(21.0, [21.0] * 60, min_std=0.1) == 0.0
    assert rolling_z_score(22.0, [21.0] * 60, min_std=0.1) == pytest.approx(10.0)
    assert rolling_z_score(5.0, [5.0], min_std=0.1) == 0.0


def test_anomalies_are_rare_in_normal_data(dataset):
    twin = DigitalTwin(dataset)
    flagged = sum(len(twin.anomalies_at(s)) for s in range(2000))
    assert flagged < 2000 * 3 * 3 * 0.01   # well under 1% of checks


def test_anomaly_detected_for_injected_spike(dataset):
    sessions = {k: [dict(r) for r in v] for k, v in dataset["sessions"].items()}
    sessions["datatraining.txt"][100]["co2_ppm"] += 2000
    twin = DigitalTwin({"sessions": sessions, "info": dataset["info"]})
    flags = [a for a in twin.anomalies_at(100) if a["room_id"] == "room-101"]
    assert any(a["parameter"] == "co2_ppm" and a["direction"] == "above" for a in flags)
