import { useCallback, useEffect, useRef, useState } from "react";
import Header from "./components/Header.jsx";
import SummaryCards from "./components/SummaryCards.jsx";
import RoomCard from "./components/RoomCard.jsx";
import BuildingMap from "./components/BuildingMap.jsx";
import AlertPanel from "./components/AlertPanel.jsx";
import EnergyChart from "./components/EnergyChart.jsx";
import TrendChart from "./components/TrendChart.jsx";
import DatasetInfo from "./components/DatasetInfo.jsx";
import Controls from "./components/Controls.jsx";
import {
  advanceRecords,
  getAnomalies,
  getConfig,
  getDatasetInfo,
  getHistory,
  getRooms,
  playbackAction,
  setPlaybackSpeed,
  updateThreshold,
} from "./services/api.js";

// How often the dashboard asks the backend for new data (milliseconds).
const REFRESH_INTERVAL_MS = 1000;
const HISTORY_POINTS = 120; // two recorded hours

export default function App() {
  const [roomsData, setRoomsData] = useState(null);
  const [history, setHistory] = useState(null);
  const [anomalies, setAnomalies] = useState(null);
  const [datasetInfo, setDatasetInfo] = useState(null);
  const [assumptions, setAssumptions] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [fetchedAt, setFetchedAt] = useState(null);
  const isMounted = useRef(true);

  const loadData = useCallback(async () => {
    try {
      const [rooms, hist, anom] = await Promise.all([getRooms(), getHistory(HISTORY_POINTS), getAnomalies()]);
      if (!isMounted.current) return;
      setRoomsData(rooms);
      setHistory(hist);
      setAnomalies(anom);
      setFetchedAt(new Date());
      setError(null);
    } catch (err) {
      if (isMounted.current) setError(err.message);
    } finally {
      if (isMounted.current) setLoading(false);
    }
  }, []);

  // Static information: loaded once.
  useEffect(() => {
    getDatasetInfo().then(setDatasetInfo).catch(() => {});
    getConfig().then((c) => setAssumptions(c.config.energy_assumptions)).catch(() => {});
  }, []);

  useEffect(() => {
    isMounted.current = true;
    loadData();
    const timer = setInterval(loadData, REFRESH_INTERVAL_MS);
    return () => {
      isMounted.current = false;
      clearInterval(timer);
    };
  }, [loadData]);

  // Wrap a backend action: run it, then refresh the dashboard.
  const act = (fn) => async (...args) => {
    try {
      await fn(...args);
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  async function handleThresholdChange(value) {
    await updateThreshold(value); // errors go back to Controls
    await loadData();
  }

  const rooms = roomsData?.rooms ?? [];
  const threshold = roomsData?.temperature_threshold_c ?? 22;
  const playback = roomsData?.playback;

  return (
    <div className="app">
      <Header lastUpdated={roomsData?.last_updated} fetchedAt={fetchedAt} connected={!error} playing={playback?.playing} />

      <main className="content">
        {error && (
          <div className="banner banner-error" role="alert">
            <strong>Problem talking to the backend.</strong> {error}
            {roomsData && <span> Showing the last data received.</span>}
          </div>
        )}

        {loading && !roomsData ? (
          <div className="loading" role="status">
            <div className="spinner" aria-hidden="true" />
            Loading the UCI dataset…
          </div>
        ) : !roomsData ? (
          <div className="empty">
            No data to show yet. Start the backend, then use “Refresh now”.
            <div>
              <button className="btn" onClick={loadData}>Refresh now</button>
            </div>
          </div>
        ) : (
          <>
            <Controls
              threshold={threshold}
              playback={playback}
              onPlay={act(() => playbackAction("play"))}
              onPause={act(() => playbackAction("pause"))}
              onReset={act(() => playbackAction("reset"))}
              onStep={act(() => advanceRecords(1))}
              onSpeed={act(setPlaybackSpeed)}
              onThresholdChange={handleThresholdChange}
            />

            <SummaryCards summary={roomsData.summary} />

            <section className="grid-two">
              <BuildingMap rooms={rooms} threshold={threshold} />
              <AlertPanel rooms={rooms} threshold={threshold} anomalies={anomalies} />
            </section>

            <section>
              <h2 className="section-title">Room details</h2>
              <div className="room-grid">
                {rooms.map((room) => (
                  <RoomCard key={room.room_id} room={room} threshold={threshold} progress={playback?.rooms?.[room.room_id]} />
                ))}
              </div>
            </section>

            <TrendChart readings={history?.readings ?? []} />
            <EnergyChart series={history?.energy_series ?? []} assumptions={assumptions} />
            <DatasetInfo info={datasetInfo} />
          </>
        )}
      </main>

      <footer className="footer">
        Academic prototype · Measurements are real historical records from the UCI Occupancy Detection dataset
        (one office room, Feb 2015), replayed as a live feed. HVAC status is a software rule; energy is an estimate.
      </footer>
    </div>
  );
}
