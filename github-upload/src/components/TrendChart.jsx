import { useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { dateAndTime, shortDateTime } from "../services/helpers.js";

const ROOMS = [
  { id: "room-101", name: "Room 101" },
  { id: "room-102", name: "Room 102" },
  { id: "conference-room", name: "Conference Room" },
];

const METRICS = [
  { key: "temperature_c", label: "Temperature", unit: "°C", digits: 2, color: "#dc2626" },
  { key: "humidity_pct", label: "Humidity", unit: "%", digits: 2, color: "#2563eb" },
  { key: "co2_ppm", label: "CO₂", unit: "ppm", digits: 0, color: "#7c3aed" },
  { key: "light_lux", label: "Light", unit: "lux", digits: 0, color: "#d97706" },
  { key: "humidity_ratio", label: "Humidity ratio", unit: "kg/kg", digits: 5, color: "#0891b2" },
  { key: "occupancy", label: "Occupancy", unit: "", digits: 0, color: "#059669" },
];

// Measured values of one room over the recent playback window.
// The X axis uses the dataset's own timestamps.
export default function TrendChart({ readings }) {
  const [roomId, setRoomId] = useState("room-101");
  const [metricKey, setMetricKey] = useState("temperature_c");
  const metric = METRICS.find((m) => m.key === metricKey);
  const isOccupancy = metric.key === "occupancy";

  const data = readings
    .filter((r) => r.room_id === roomId)
    .map((r) => ({ timestamp: r.timestamp, value: r[metric.key], source: r.source_file }));

  const format = (v) =>
    isOccupancy ? (v === 1 ? "Occupied" : "Unoccupied") : `${Number(v).toFixed(metric.digits)} ${metric.unit}`;

  return (
    <div className="card">
      <div className="chart-head">
        <h2 className="section-title">Measured trends <span className="tag tag-real">real data</span></h2>
        <div className="chart-filters">
          <select value={roomId} onChange={(e) => setRoomId(e.target.value)} aria-label="Room">
            {ROOMS.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
          <div className="tabs" role="tablist">
            {METRICS.map((m) => (
              <button
                key={m.key}
                role="tab"
                aria-selected={m.key === metricKey}
                className={`tab ${m.key === metricKey ? "tab-active" : ""}`}
                onClick={() => setMetricKey(m.key)}
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>
      </div>
      <p className="muted">
        Last {data.length} recorded minutes up to the current playback position
        {data[0] && <> ({data[0].source})</>}.
      </p>

      {data.length === 0 ? (
        <div className="empty">No records yet.</div>
      ) : (
        <div className="chart-box">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 10, right: 20, left: 10, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis
                dataKey="timestamp"
                tickFormatter={shortDateTime}
                tick={{ fontSize: 12 }}
                minTickGap={40}
                label={{ value: "Recorded time (dataset)", position: "insideBottom", offset: -12, fontSize: 12 }}
              />
              <YAxis
                tick={{ fontSize: 12 }}
                domain={isOccupancy ? [0, 1] : ["auto", "auto"]}
                ticks={isOccupancy ? [0, 1] : undefined}
                tickFormatter={isOccupancy ? (v) => (v === 1 ? "Occ." : "Empty") : (v) => Number(v).toFixed(metric.digits > 2 ? 4 : metric.digits)}
                width={isOccupancy ? 50 : 70}
                label={isOccupancy ? undefined : { value: metric.unit, angle: -90, position: "insideLeft", fontSize: 12 }}
              />
              <Tooltip labelFormatter={dateAndTime} formatter={(v) => [format(v), metric.label]} />
              <Legend verticalAlign="top" height={24} />
              <Line
                type={isOccupancy ? "stepAfter" : "monotone"}
                dataKey="value"
                name={`${metric.label}${metric.unit ? ` (${metric.unit})` : ""}`}
                stroke={metric.color}
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
