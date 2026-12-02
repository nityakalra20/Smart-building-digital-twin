function Card({ label, value, unit, note }) {
  return (
    <div className="card summary-card">
      <div className="summary-label">{label}</div>
      <div className="summary-value">
        {value}
        <span className="summary-unit">{unit}</span>
      </div>
      {note && <div className="summary-note">{note}</div>}
    </div>
  );
}

export default function SummaryCards({ summary }) {
  const show = (v, digits = 1) => (v === null || v === undefined ? "--" : Number(v).toFixed(digits));

  return (
    <section className="summary-grid" aria-label="Building summary">
      <Card label="Average temperature" value={show(summary.average_temperature_c)} unit=" °C" note="measured, 3 rooms" />
      <Card label="Average humidity" value={show(summary.average_humidity_pct)} unit=" %" note="measured, 3 rooms" />
      <Card label="Average CO₂" value={show(summary.average_co2_ppm, 0)} unit=" ppm" note="measured, 3 rooms" />
      <Card
        label="Rooms occupied"
        value={summary.rooms_occupied}
        unit={` of ${summary.room_count}`}
        note="dataset records occupied yes/no only"
      />
      <Card
        label="Estimated energy"
        value={show(summary.total_energy_kwh * 1000, 1)}
        unit=" Wh"
        note="ESTIMATE for the latest minute, all rooms"
      />
    </section>
  );
}
