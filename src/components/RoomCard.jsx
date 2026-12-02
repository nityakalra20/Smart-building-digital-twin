import { CONDITION_LABELS, dateAndTime, occupancyLabel, roomCondition } from "../services/helpers.js";

export default function RoomCard({ room, threshold, progress }) {
  const condition = roomCondition(room, threshold);
  const hvacOn = room.hvac_status === "ON";

  return (
    <article className={`card room-card room-${condition}`}>
      <div className="room-card-top">
        <h3>{room.room_name}</h3>
        <span className={`occ-badge ${room.occupied ? "occ-yes" : "occ-no"}`}>{occupancyLabel(room)}</span>
      </div>

      <div className="room-temp">{room.temperature_c.toFixed(1)} °C</div>
      <div className="room-condition">{CONDITION_LABELS[condition]}</div>

      <dl className="room-stats">
        <div><dt>Humidity</dt><dd>{room.humidity_pct.toFixed(1)} %</dd></div>
        <div><dt>CO₂</dt><dd>{room.co2_ppm.toFixed(0)} ppm</dd></div>
        <div><dt>Light</dt><dd>{room.light_lux.toFixed(0)} lux</dd></div>
        <div><dt>Humidity ratio</dt><dd>{room.humidity_ratio.toFixed(5)}</dd></div>
        <div className="derived">
          <dt>HVAC (rule)</dt>
          <dd><span className={`hvac-badge ${hvacOn ? "hvac-on" : "hvac-off"}`}>HVAC {room.hvac_status}</span></dd>
        </div>
        <div className="derived"><dt>Energy (estimate)</dt><dd>{(room.energy_kwh * 1000).toFixed(1)} Wh/min</dd></div>
      </dl>

      <div className="room-source">
        Recorded <strong>{dateAndTime(room.timestamp)}</strong>
        <br />
        {room.source_file}, line {room.source_line}
        {progress && <> · record {progress.position.toLocaleString()} / {progress.total_records.toLocaleString()}</>}
      </div>
      {progress && (
        <div className="progress" aria-label="Session progress">
          <div className="progress-bar" style={{ width: `${progress.progress_pct}%` }} />
        </div>
      )}
    </article>
  );
}
