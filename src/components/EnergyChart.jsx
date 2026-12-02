import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const ROOM_LINES = [
  { key: "room-101", name: "Room 101", color: "#2563eb" },
  { key: "room-102", name: "Room 102", color: "#059669" },
  { key: "conference-room", name: "Conference Room", color: "#d97706" },
];

// ESTIMATED energy. The dataset has no energy measurements, so these values come
// from assumed power figures applied to the recorded occupancy and the HVAC rule.
export default function EnergyChart({ series, assumptions }) {
  const data = series.map((point) => {
    const row = { step: point.step, total: point.total_energy_kwh * 1000 };
    for (const [room, kwh] of Object.entries(point.by_room)) row[room] = kwh * 1000;
    return row;
  });

  return (
    <div className="card">
      <h2 className="section-title">
        Energy use <span className="tag tag-estimate">estimate — not measured</span>
      </h2>
      <p className="muted">
        Estimated Wh per recorded minute = (base load
        {assumptions ? ` ${assumptions.base_load_kw} kW` : ""} + {assumptions ? `${assumptions.occupied_load_kw} kW ` : ""}
        when occupied + room HVAC power when the rule says ON) × 1 minute. The power figures are assumptions.
      </p>

      {data.length === 0 ? (
        <div className="empty">No history yet.</div>
      ) : (
        <div className="chart-box">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 10, right: 20, left: 10, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis
                dataKey="step"
                tick={{ fontSize: 12 }}
                minTickGap={30}
                label={{ value: "Playback step (1 step = 1 recorded minute)", position: "insideBottom", offset: -12, fontSize: 12 }}
              />
              <YAxis tick={{ fontSize: 12 }} label={{ value: "Wh (est.)", angle: -90, position: "insideLeft", fontSize: 12 }} />
              <Tooltip labelFormatter={(s) => `Step ${s}`} formatter={(value) => `${Number(value).toFixed(1)} Wh (estimated)`} />
              <Legend verticalAlign="top" height={24} />
              <Line type="stepAfter" dataKey="total" name="Total (est.)" stroke="#111827" strokeWidth={3} dot={false} isAnimationActive={false} />
              {ROOM_LINES.map((line) => (
                <Line key={line.key} type="stepAfter" dataKey={line.key} name={line.name} stroke={line.color} strokeWidth={1.5} strokeDasharray="5 3" dot={false} isAnimationActive={false} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
