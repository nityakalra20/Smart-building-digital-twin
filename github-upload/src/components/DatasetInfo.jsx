import { dateAndTime } from "../services/helpers.js";

const ROOM_ORDER = ["room-101", "room-102", "conference-room"];

// Where the numbers come from, and what was loaded.
export default function DatasetInfo({ info }) {
  if (!info) return null;
  const byFile = Object.fromEntries(info.files.map((f) => [f.file, f]));

  return (
    <div className="card">
      <h2 className="section-title">Data source</h2>
      <p className="muted">
        <a href={info.source_url} target="_blank" rel="noreferrer">UCI Occupancy Detection dataset</a>: real
        measurements from one office room, about one record per minute. {info.note}
      </p>
      <table className="info-table">
        <thead>
          <tr><th>Room</th><th>File</th><th>Records</th><th>Recorded</th><th>Occupied</th></tr>
        </thead>
        <tbody>
          {ROOM_ORDER.filter((id) => info.room_mapping[id]).map((id) => {
            const m = info.room_mapping[id];
            const f = byFile[m.source_file];
            return (
              <tr key={id}>
                <td>{m.room_name}</td>
                <td><code>{m.source_file}</code></td>
                <td>{f.records.toLocaleString()}</td>
                <td>{dateAndTime(f.first_timestamp).slice(0, 16)} → {dateAndTime(f.last_timestamp).slice(0, 16)}</td>
                <td>{Math.round((f.occupied_records / f.records) * 100)}%</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="muted info-foot">
        {info.total_records.toLocaleString()} records loaded · {info.invalid_rows} invalid rows · {info.duplicate_rows} duplicate timestamps
      </p>
      <ul className="provenance">
        <li><span className="tag tag-real">real</span> temperature, humidity, light, CO₂, humidity ratio, occupied yes/no, timestamps</li>
        <li><span className="tag tag-derived">derived</span> HVAC ON/OFF (threshold rule), anomaly flags</li>
        <li><span className="tag tag-estimate">estimate</span> energy use (assumed power figures)</li>
      </ul>
    </div>
  );
}
