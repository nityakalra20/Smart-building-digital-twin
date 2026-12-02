# Demonstration Guide (4–5 minutes)

## Before the evaluation (10 minutes earlier)

1. Check that `data/occupancy/` has `datatraining.txt`, `datatest.txt` and `datatest2.txt`.
2. Terminal 1: `cd backend`, activate the virtual environment, `python app.py`. Confirm it prints `loaded 20560 records (0 invalid, 0 duplicates)`.
3. Terminal 2: `cd frontend`, `npm run dev`.
4. Open http://localhost:5173 and confirm "Backend connected" and "Playback running".
5. Run `python -m pytest -v` once in a third terminal (79 passed).
6. Backup if the live demo fails: screenshots of the dashboard and the test output.

## Script

| Time | What to do | What to say |
|---|---|---|
| 0:00–0:40 | Point at the green **Real Dataset · UCI Occupancy** badge, then scroll to **Data source** | "The twin is driven by real measurements from the UCI Occupancy Detection dataset: 20,560 records, one per minute, from an office in February 2015. The dataset has three recording sessions, so each of my three rooms replays one of them. Nothing is randomly generated." |
| 0:40–1:30 | Show a room card: temperature, humidity, CO₂, light, humidity ratio, Occupied/Unoccupied, recorded time, file and line | "Every value on this card is the exact recorded value. You can see the file and line it came from. Occupancy in this dataset is yes/no, so I show Occupied or Unoccupied, not a number of people." |
| 1:30–2:15 | Change **Speed** to 30x and watch the cards, progress bars and charts move | "Playback reads the records in time order and feeds them into the twin, like a live monitoring feed. At 1x one recorded minute passes per second; at 30x, thirty. The times shown are the dataset's own timestamps." |
| 2:15–2:45 | Press **Pause**, then **Next record** twice, then **Play** | "Pause holds the exact position; nothing is skipped. I can step one record at a time." |
| 2:45–3:30 | Set the threshold to **21** and **Apply**, then back to **22** | "HVAC is a software rule applied to the real temperature. It isn't measured; the dataset has no HVAC data, which is why it's marked with an asterisk." |
| 3:30–4:00 | Show **Alerts** (threshold alerts, plus any yellow anomaly flags and the "flagged earlier" list) | "Unusual readings are flagged with a rolling z-score against the previous hour. They are flags to investigate, not confirmed faults." |
| 4:00–4:30 | Scroll to **Measured trends** (switch to CO₂ and Occupancy), then **Energy use** | "The trend chart is real data with real timestamps. Notice CO₂ rising while the room is occupied. The energy chart is clearly labelled as an estimate, because the dataset has no energy readings, and the assumptions are written above it." |
| 4:30–5:00 | Show the pytest output | "79 tests cover loading and validation of the dataset, playback not skipping records, the API, the HVAC rule and anomaly detection." |

## Be ready to say honestly

- The dataset is one room; my three rooms replay three different recording periods of it.
- Occupancy is binary; people counts are unknown.
- HVAC status is a rule and energy is an estimate; neither is measured.
- Anomaly flags are statistical only.

## If something goes wrong

| Problem | Quick fix |
|---|---|
| Backend prints "Dataset file not found" | Put the three `.txt` files in `data/occupancy/` (or set `DATASET_DIR`) |
| "Cannot reach the backend" | Terminal 1 is not running; start `python app.py` |
| Port 5173 or 5001 already used | Close the old terminal running it and start again |
| Numbers are not moving | Press **Play** (playback may be paused) |
| Want to start from the beginning | Press **Reset**, then **Play** |
