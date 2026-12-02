import { shortDateTime } from "../services/helpers.js";

// Two kinds of alert:
//  1. Threshold alerts: a room's measured temperature is above the HVAC threshold.
//  2. Statistical anomalies: a reading is unusual compared with the previous hour
//     of the same recording (rolling z-score). These are flags to look at, not
//     confirmed faults.
export default function AlertPanel({ rooms, threshold, anomalies }) {
  const hot = rooms.filter((room) => room.temperature_c > threshold);
  const current = anomalies?.current ?? [];
  const recent = (anomalies?.recent ?? []).slice(0, 6);
  const total = hot.length + current.length;

  return (
    <div className="card">
      <h2 className="section-title">
        Alerts <span className="count">{total}</span>
      </h2>

      {hot.length === 0 && current.length === 0 && (
        <p className="all-clear">✔ No room above {threshold.toFixed(1)} °C and no unusual readings right now.</p>
      )}

      <ul className="alert-list">
        {hot.map((room) => (
          <li key={room.room_id} className="alert-item">
            <strong>{room.room_name}</strong> is {room.temperature_c.toFixed(1)} °C —{" "}
            {(room.temperature_c - threshold).toFixed(1)} °C above the {threshold.toFixed(1)} °C threshold.
            <div className="alert-sub">Recorded {shortDateTime(room.timestamp)} · HVAC rule: {room.hvac_status}</div>
          </li>
        ))}
        {current.map((a) => (
          <li key={`${a.room_id}-${a.parameter}`} className="alert-item alert-anomaly">
            <strong>{a.room_name}</strong>: unusual {a.label} {a.value} {a.unit} ({a.direction} the last hour, z = {a.z_score})
            <div className="alert-sub">Recorded {shortDateTime(a.timestamp)} · statistical flag, not a confirmed fault</div>
          </li>
        ))}
      </ul>

      {recent.length > 0 && (
        <>
          <h3 className="subhead">Flagged earlier in this playback</h3>
          <ul className="recent-list">
            {recent.map((a) => (
              <li key={`${a.step}-${a.room_id}-${a.parameter}`}>
                {shortDateTime(a.timestamp)} · {a.room_name} · {a.label} {a.value} {a.unit} (z = {a.z_score})
              </li>
            ))}
          </ul>
        </>
      )}
      {anomalies?.method && <p className="muted method">{anomalies.method}</p>}
    </div>
  );
}
