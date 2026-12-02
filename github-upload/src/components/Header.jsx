import { dateAndTime } from "../services/helpers.js";

export default function Header({ lastUpdated, fetchedAt, connected, playing }) {
  return (
    <header className="header">
      <div className="header-inner">
        <div>
          <h1>Smart Building Digital Twin</h1>
          <p className="subtitle">Three rooms replaying real recorded measurements</p>
        </div>
        <div className="header-right">
          <span className="data-badge" title="UCI Occupancy Detection dataset, recorded February 2015">
            Real Dataset · UCI Occupancy
          </span>
          <span className={`play-pill ${playing ? "play-pill-on" : ""}`}>
            {playing ? "▶ Playback running" : "❚❚ Playback paused"}
          </span>
          <span className={`connection ${connected ? "connection-ok" : "connection-bad"}`}>
            <span className="dot" /> {connected ? "Backend connected" : "Backend unavailable"}
          </span>
          <span className="last-updated">
            Latest record: <strong>{dateAndTime(lastUpdated)}</strong>
            {fetchedAt && <> · fetched {fetchedAt.toLocaleTimeString()}</>}
          </span>
        </div>
      </div>
    </header>
  );
}
