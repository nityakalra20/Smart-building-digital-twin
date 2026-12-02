# Smart Building Digital Twin

A software prototype of a **digital twin** of a small building (three rooms). A Python/Flask backend replays **real historical measurements** from the UCI Occupancy Detection dataset record by record, applies a rule-based HVAC control, flags unusual readings and exposes everything as a REST API. A React dashboard shows the rooms, alerts, measured trends and an energy estimate as a live monitoring view.

> **What is real and what is not.** Temperature, humidity, light, CO₂, humidity ratio, occupied/unoccupied and timestamps are **real recorded values** from the dataset. HVAC ON/OFF is a **software rule** applied to the real temperature (no HVAC is controlled, and the dataset has no HVAC data). Energy is an **estimate** from assumed power figures (the dataset has no energy readings). The dashboard labels each of these.

---

## 1. Project overview and objectives

**Overview.** The system keeps a virtual model (the "twin") of three rooms: Room 101, Room 102 and a Conference Room. Each room is fed one recorded minute at a time from the dataset, and the dashboard mirrors that state.

**Objectives**

1. Load and validate a real public sensor dataset.
2. Replay the records chronologically as a live feed (play, pause, step, reset, speed).
3. Apply a configurable rule-based HVAC control (default threshold 22 °C).
4. Detect unusual readings statistically.
5. Provide a documented REST API returning JSON.
6. Present the state, alerts, trends and an energy estimate in a React dashboard.
7. Verify the logic and API with automated tests.

## 2. The dataset

**UCI Occupancy Detection dataset** — https://archive.ics.uci.edu/dataset/357/occupancy+detection

Measurements from **one office room** in February 2015, about one record per minute.

| File | Records | Recorded | Mapped to |
|---|---|---|---|
| `datatraining.txt` | 8,143 | 2015-02-04 17:51 → 2015-02-10 09:33 | Room 101 |
| `datatest.txt` | 2,665 | 2015-02-02 14:19 → 2015-02-04 10:43 | Room 102 |
| `datatest2.txt` | 9,752 | 2015-02-11 14:48 → 2015-02-18 09:19 | Conference Room |
| **Total** | **20,560** | 0 invalid rows, 0 duplicate timestamps | |

Columns: `date`, `Temperature` (°C), `Humidity` (%), `Light` (lux), `CO2` (ppm), `HumidityRatio` (kg water / kg air), `Occupancy` (0 = unoccupied, 1 = occupied).

**Room mapping.** The three files are three separate recording sessions of the same room. Giving each dashboard room its own session means every room shows genuine measurements and no room's numbers are copied into another. The honest limitation: the three "rooms" are really one room on different dates, so they are not simultaneous and do not influence each other.

**Occupancy is binary.** The dataset says only whether the room was occupied, not how many people were in it. The dashboard shows *Occupied / Unoccupied* and the summary shows *rooms occupied (x of 3)*, never a head count.

## 3. System architecture

```
┌────────────────────┐   JSON over HTTP (REST)   ┌────────────────────────────────┐
│  React dashboard   │ ────────────────────────► │  Flask backend (app.py)        │
│  (Vite, port 5173) │ ◄──────────────────────── │  port 5001                     │
│  polls every 1 s   │                           │  ┌──────────────────────────┐  │
└────────────────────┘                           │  │ dataset_loader.py        │  │
                                                 │  │  read + validate, once   │  │
                                                 │  └────────────┬─────────────┘  │
                                                 │  ┌────────────▼─────────────┐  │
                                                 │  │ digital_twin.py          │  │
                                                 │  │  playback position       │  │
                                                 │  │  HVAC rule, energy est., │  │
                                                 │  │  anomaly detection       │  │
                                                 │  └──────────────────────────┘  │
                                                 └───────────────┬────────────────┘
                                                                 ▲ read-only
                                                  data/occupancy/*.txt (UCI dataset)
```

| File | Responsibility |
|---|---|
| `backend/dataset_loader.py` | Reads the three files once, validates columns, timestamps, numbers and 0/1 occupancy, reports invalid and duplicate rows, sorts by time |
| `backend/digital_twin.py` | Room-to-file mapping, playback state, HVAC rule on real temperature, energy estimate, rolling z-score anomalies, background playback thread |
| `backend/app.py` | Flask app, REST endpoints, JSON errors, CORS |
| `backend/simulator.py` | Room definitions, the pure HVAC rule `decide_hvac()` and config limits (reused). Its random generator is no longer used by the app |
| `backend/storage.py` | CSV helper from the earlier simulated version; kept and tested, not used by the app |
| `frontend/src/services/api.js` | All HTTP calls to the backend |
| `frontend/src/components/` | Header, Controls (playback + threshold), SummaryCards, BuildingMap, AlertPanel, RoomCard, TrendChart, EnergyChart, DatasetInfo |

## 4. How ingestion works

1. `create_app()` calls `load_dataset()` **once** at start-up; the records stay in memory, so requests never re-read the files.
2. The folder is `data/occupancy/` by default, or the `DATASET_DIR` environment variable. No absolute paths are hard-coded.
3. Each file's header has 7 names but each row has 8 values (a leading row number); the loader handles both. Dates may be quoted or not.
4. A row with the wrong number of values, a bad timestamp, a non-numeric value or an Occupancy other than 0/1 is **counted and reported** (`invalid_rows`, with line numbers), never silently dropped.
5. **Duplicate timestamps** within a file: the first record is kept, the rest are counted in `duplicate_rows`.
6. Records are sorted by timestamp and keep their `source_file` and `source_line` for traceability.
7. The original files are only read, never modified.

If a file is missing the backend stops with a clear message telling you where to put the files.

## 5. How playback works

- One shared **step counter**. At step *s*, each room shows record *s mod (session length)* of its own file.
- **Play** starts a single background thread that adds 1 to the step every `1 / speed` seconds. At **1x** one recorded minute passes per real second; speeds are 1x, 2x, 5x, 10x, 30x.
- **Pause** stops the counter, and **Play** carries on from the same record, so nothing is skipped. **Next record** advances one record by hand (while paused).
- **Reset** pauses and returns to the start position (step 59, so the first hour of history is on screen).
- When a session reaches its last record it starts again from its first record; the room's `loop` counter goes up. Each room card shows the record number and a progress bar.
- All displayed times are the **dataset's timestamps**, not the computer's clock.
- The backend starts in playing mode at 1x. Only one playback thread can exist (`use_reloader=False` and a start-once guard).

## 6. Derived values

**HVAC rule.** `decide_hvac(temperature, threshold)`: ON above the threshold, OFF at or below it. The default is 22 °C because the recorded room stays between 19 and 24.4 °C. It can be changed from the dashboard (15–40 °C).

**Energy estimate (not measured).** Per recorded minute, per room:
`(0.3 kW base + 0.5 kW if occupied + room HVAC kW if the rule says ON) × 1/60 h`.
HVAC power is the room's assumed value (2.0 / 1.8 / 2.5 kW). These figures are assumptions, shown on the dashboard as *estimate — not measured*.

**Anomaly detection.** For temperature, humidity and CO₂, each new value is compared with the previous 60 records (one hour) of the same session using a z-score. It is flagged when |z| ≥ 4. The standard deviation has a floor (0.1 °C, 0.3 %, 15 ppm) so a flat window cannot divide by zero or flag sensor-resolution noise. Light is not checked because lights switching on and off is normal. Flags are shown as "statistical flag, not a confirmed fault", with the parameter, value, z-score and recorded time. Over the first 10,000 steps about 50 of 90,000 checks are flagged.

## 7. Installation and running (VS Code)

**Requirements:** Python 3.10+ and Node.js 18+. Make sure the three dataset files are in `data/occupancy/`.

Open the project folder in VS Code and open **two terminals** (Terminal → New Terminal).

### Terminal 1 – backend

```bash
cd backend
python -m venv venv
# Windows:      venv\Scripts\activate
# macOS/Linux:  source venv/bin/activate
pip install -r requirements.txt
python app.py
```

You should see `[dataset] loaded 20560 records (0 invalid, 0 duplicates)`. The API runs on **http://127.0.0.1:5001**.

### Terminal 2 – frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.

### Tests

```bash
cd backend
python -m pytest -v
```

## 8. API documentation

Base URL `http://127.0.0.1:5001`. Every response has the form
`{"success": true, "data": {...}}` or `{"success": false, "error": {"code": "...", "message": "..."}}`.

| Method & path | Purpose |
|---|---|
| `GET /api/health` | Status, `data_source: "uci_dataset"`, number of records loaded |
| `GET /api/rooms` | Current record of each room (real fields + HVAC rule + energy estimate + source file/line), building summary, threshold, playback status |
| `GET /api/history?limit=60&room_id=room-101` | The last `limit` playback steps (1–1000) up to the current one, oldest first, plus an estimated-energy series |
| `POST /api/simulation/step` | Advance playback by `{"steps": n}` records (1–500, default 1). Name kept for compatibility |
| `GET /api/playback` | Playing/paused, speed, step, and per-room position, total, loop and progress |
| `POST /api/playback/play` · `/pause` · `/reset` | Playback control |
| `GET /api/config` | Threshold, playback speed, energy assumptions, anomaly settings, room-to-file mapping |
| `PUT /api/config` | `{"temperature_threshold_c": 22.5}` (15–40) and/or `{"playback_speed": 10}` (1, 2, 5, 10, 30) |
| `GET /api/dataset/info` | Records per file, invalid and duplicate counts, date range, occupied/unoccupied counts, room mapping |
| `GET /api/anomalies` | Anomalies at the current record, recent anomalies from this playback, method description |

Errors: `400 INVALID_LIMIT`, `400 INVALID_STEPS`, `400 INVALID_JSON`, `400 INVALID_CONFIG`, `404 UNKNOWN_ROOM`, `404 UNKNOWN_ACTION`; unknown routes return JSON `404`, wrong methods JSON `405`.

```bash
curl http://127.0.0.1:5001/api/rooms
curl http://127.0.0.1:5001/api/dataset/info
curl -X POST http://127.0.0.1:5001/api/playback/pause
curl -X POST -H "Content-Type: application/json" -d '{"steps": 10}' http://127.0.0.1:5001/api/simulation/step
curl -X PUT -H "Content-Type: application/json" -d '{"playback_speed": 30}' http://127.0.0.1:5001/api/config
```

## 9. Testing

`python -m pytest -v` runs **79 tests** in 4 files:

- `test_dataset.py` – all three files load with the right counts and date range; records are chronological and traceable; first record matches the file; occupancy is binary; quoted and unquoted dates; bad rows reported with line numbers; duplicates kept-first and counted; unsorted input is sorted; missing column / missing file errors; playback never skips records; pause holds position; sessions loop correctly; invalid speed rejected; only one playback thread; energy formula; z-score with a flat window; anomalies are rare in normal data and an injected spike is detected.
- `test_api.py` – every endpoint, the exact dataset values in `/api/rooms`, separate sessions per room, HVAC rule, binary occupancy in the summary, step/playback/reset, history window and ordering, config validation, dataset info, missing-dataset error, JSON 404/405.
- `test_logic.py` – the HVAC rule and the original simulator logic.
- `test_storage.py` – the CSV helper.

Also checked: `npm run build` succeeds, and the dashboard was loaded in headless Chromium with both servers running (playback at 30x, no console errors).

## 10. Known limitations

- The dataset is **one room**. The three dashboard rooms replay three different recording periods of it, so they are not simultaneous and are not three physical rooms.
- Occupancy is only occupied/unoccupied; the number of people is unknown.
- There are no measured energy or HVAC values. HVAC is a threshold rule and energy is an estimate from assumed figures.
- Anomaly flags are statistical and not confirmed faults; the window and threshold are fixed in code.
- Playback position and threshold are kept in memory and reset when the backend restarts.
- Polling every second rather than WebSockets. No authentication; Flask's development server is not for production.
- Recharts 2.x is used; npm notes that this branch is no longer actively maintained.

## 11. Future enhancements

- Real-time sensors (e.g. via MQTT) feeding the same twin model.
- A dataset with several rooms and metered energy, to replace the estimate.
- Occupancy prediction from CO₂/light (the purpose of the original dataset).
- Hysteresis or PID HVAC control; a database instead of in-memory state; WebSockets.
