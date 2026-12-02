# Viva Preparation: Questions and Answers

Answers are written so you can say them in your own words. Where it helps, they point to the file in this project.

---

**1. What is a digital twin?**
A digital twin is a virtual model of a real object, building or system that mirrors its state using data. It lets you monitor it, test rules and predict problems without touching the real thing. In this project the "twin" is a software model of three rooms, with the state shown on a dashboard.

**2. Where does the data come from?**
From the UCI Occupancy Detection dataset: 20,560 real measurements, about one per minute, recorded in one office room in February 2015 (temperature, humidity, light, CO₂, humidity ratio and occupied yes/no). The dataset has three files, which are three recording sessions, and each of my three rooms replays one of them. So every value on screen is a real recorded value, and no room's numbers are copied into another. The honest limitation is that it is one physical room on different dates.

**3. How does playback work?**
`digital_twin.py` keeps one step counter. At step s each room shows record s mod (length of its file). When playing, one background thread adds 1 to the counter every 1/speed seconds, so at 1x one recorded minute passes per second and at 30x thirty. Pause stops the counter, so no record is skipped. Reset returns to the start. When a file ends, that room starts its file again. The dashboard shows the dataset's own timestamps, not the computer clock.

**4. Why is the HVAC rule a separate pure function?**
`decide_hvac()` has no side effects, so the same input always gives the same output and it is easy to test. The playback code just applies it to each real temperature.

**5. What does Flask do in this project?**
Flask is a Python web framework. It receives HTTP requests from the dashboard, calls my Python logic, and returns JSON. It also loads the dataset once at start-up and runs the background thread that advances the playback.

**6. What are a REST API and JSON?**
A REST API lets programs communicate over HTTP using URLs and methods: GET to read, POST to create or trigger, PUT to update. JSON is a text format for data made of keys and values, for example `{"temperature_c": 25.7}`. Both Python and JavaScript can read it easily. All my responses have the form `{"success": true, "data": ...}` or `{"success": false, "error": ...}`.

**7. How does React receive and display the data?**
`api.js` uses `fetch()` to call `/api/rooms` and `/api/history`. `App.jsx` stores the result in state with `useState`. When state changes React re-renders the components (summary cards, room cards, chart). A `setInterval` inside `useEffect` repeats the fetch every second, and it is cleaned up when the page closes.

**8. What is CORS and why is Flask-CORS used?**
Browsers block a page from one origin (localhost:5173) calling a server on another origin (localhost:5001) unless the server allows it. Flask-CORS adds the permission headers for my frontend's origin.

**9. How does the HVAC threshold logic work?**
If temperature is greater than the threshold (default 26 °C), HVAC is ON. If it is equal to or below, HVAC is OFF. The threshold can be changed from the dashboard (`PUT /api/config`), and the latest readings update immediately. It is a software rule only; no physical HVAC is controlled.

**10. How is the dataset loaded and validated?**
`dataset_loader.py` reads the three files once when the backend starts and keeps them in memory. It checks the required columns, parses timestamps, converts numbers, and checks that Occupancy is 0 or 1. Bad rows are counted and reported with their line numbers, not hidden. Duplicate timestamps keep the first record and are counted. Records are sorted by time and keep their file name and line number. The current files have 0 invalid rows and 0 duplicates. The files are never modified.

**11. How are the charts generated?**
`GET /api/history` returns the last 120 playback steps up to the current one. The *Measured trends* chart shows one room and one measurement (temperature, humidity, CO₂, light, humidity ratio or occupancy) with the dataset timestamps on the X axis. The *Energy use* chart shows the estimated energy per minute and is labelled as an estimate.

**12. How are alerts generated?**
Two kinds. Threshold alerts: a room's measured temperature is above the HVAC threshold. Anomaly flags: each new temperature, humidity and CO₂ value is compared with the previous hour of the same recording using a z-score, and flagged when |z| ≥ 4. The standard deviation has a minimum value so a flat window cannot divide by zero. Flags are described as 'statistical, not a confirmed fault'.

**13. How is the energy estimate calculated, and is it real?**
It is not real: the dataset has no energy readings. Per recorded minute: (0.3 kW base + 0.5 kW if occupied + the room's HVAC power if the rule says ON) × 1/60 hour. These power figures are assumptions, and the dashboard labels the value as an estimate.

**14. How did you avoid running two playback loops?**
`PlaybackLoop` has a `_started` flag so `start()` only works once, and `python app.py` runs Flask with `use_reloader=False`. A test checks that the second start is ignored.

**15. How was the system tested?**
With pytest: 79 tests. They cover loading all three files with the right counts, validation of bad rows, duplicates and missing files, chronological order, binary occupancy, playback not skipping records, pause, looping, every API endpoint, the HVAC rule, the energy formula, and anomaly detection (rare on normal data, detects an injected spike). I also ran both servers and checked the dashboard in a browser.

**16. What happens if the backend is not running?**
`api.js` catches the failed request and the dashboard shows a red banner with a helpful message. It keeps showing the last data and reconnects automatically at the next refresh.

**17. What are the current limitations?**
The dataset is one room, so my three rooms are three recording periods of it; occupancy is only yes/no; HVAC and energy are not measured (rule and estimate); anomaly flags are statistical only; playback position and threshold reset when the backend restarts; polling instead of live push; Flask's development server is not for production; the front end has no automated tests.

**18. What would you improve next?**
Connect real sensors (for example MQTT) to the same twin, use a multi-room dataset with metered energy, predict occupancy from CO₂ and light (what the dataset was made for), add hysteresis to the HVAC rule, a database and WebSockets.

**19. Why Vite instead of Create React App?**
Vite starts faster, needs little configuration and is the commonly recommended way to start a React project today.

**20. Why is the default threshold 22 °C?**
The recorded room stays between 19 and 24.4 °C, so a 26 °C threshold would never trigger. At 22 °C the rule switches on during warmer occupied periods, which makes the demonstration meaningful. It can be changed from the dashboard.

---

### Tip for the viva
If you are asked something you do not know, explain what you do know and say how you would find out. Be honest about what is measured (the dataset values), what is derived (HVAC rule, anomaly flags), what is estimated (energy) and what has and has not been tested.
