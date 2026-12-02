import { useEffect, useState } from "react";

const SPEEDS = [1, 2, 5, 10, 30];

// Playback controls and the HVAC threshold.
export default function Controls({ threshold, playback, onPlay, onPause, onStep, onReset, onSpeed, onThresholdChange }) {
  const [inputValue, setInputValue] = useState(String(threshold));
  const [message, setMessage] = useState(null); // {type: "ok" | "error", text}
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setInputValue(String(threshold));
  }, [threshold]);

  async function applyThreshold(event) {
    event.preventDefault();
    const number = Number(inputValue);
    if (inputValue.trim() === "" || Number.isNaN(number)) {
      setMessage({ type: "error", text: "Please enter a number, for example 22." });
      return;
    }
    setBusy(true);
    try {
      await onThresholdChange(number);
      setMessage({ type: "ok", text: `Threshold set to ${number} °C.` });
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  const playing = playback?.playing;

  return (
    <section className="card controls">
      <div className="playback">
        <span className="control-label">Playback</span>
        {playing ? (
          <button className="btn btn-primary" onClick={onPause}>❚❚ Pause</button>
        ) : (
          <button className="btn btn-primary" onClick={onPlay}>▶ Play</button>
        )}
        <button className="btn" onClick={onStep} disabled={playing}>Next record</button>
        <button className="btn" onClick={onReset}>Reset</button>
        <label className="speed">
          Speed
          <select value={playback?.speed ?? 1} onChange={(e) => onSpeed(Number(e.target.value))}>
            {SPEEDS.map((s) => (
              <option key={s} value={s}>{s}x</option>
            ))}
          </select>
        </label>
        <span className="muted inline">1x = one recorded minute per second</span>
      </div>

      <form className="threshold-form" onSubmit={applyThreshold}>
        <label htmlFor="threshold">HVAC threshold (°C)</label>
        <input id="threshold" type="number" step="0.5" value={inputValue} onChange={(e) => setInputValue(e.target.value)} />
        <button className="btn" type="submit" disabled={busy}>Apply</button>
      </form>

      <p className="rule-note">
        Rule: HVAC is ON when a room's measured temperature is above {threshold.toFixed(1)} °C. This is a software
        rule applied to the recorded data — the dataset does not contain HVAC or energy measurements.
      </p>
      {message && <p className={`form-message form-${message.type}`}>{message.text}</p>}
    </section>
  );
}
