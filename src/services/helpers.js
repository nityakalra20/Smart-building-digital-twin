// helpers.js - small display helpers shared by several components.

// How far below the threshold counts as "approaching" (in °C).
const WARNING_MARGIN_C = 1.0;

// Returns "hot" (above threshold), "warm" (within 1°C below it) or "normal".
export function roomCondition(room, thresholdC) {
  if (room.temperature_c > thresholdC) return "hot";
  if (room.temperature_c > thresholdC - WARNING_MARGIN_C) return "warm";
  return "normal";
}

export const CONDITION_LABELS = {
  hot: "Above threshold",
  warm: "Near threshold",
  normal: "Comfortable",
};

// Timestamps from the backend look like "2026-10-28T16:27:16".
// Cutting the text avoids time-zone confusion in the browser.
export function timeOnly(timestamp) {
  return timestamp ? timestamp.slice(11, 19) : "--";
}

export function dateAndTime(timestamp) {
  return timestamp ? timestamp.replace("T", " ") : "--";
}

// "2015-02-04T17:51:00" -> "Feb 4 17:51" (dataset time, not the computer's clock).
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function shortDateTime(timestamp) {
  if (!timestamp) return "--";
  const month = MONTHS[Number(timestamp.slice(5, 7)) - 1];
  return `${month} ${Number(timestamp.slice(8, 10))} ${timestamp.slice(11, 16)}`;
}

export const occupancyLabel = (room) => (room.occupied ? "Occupied" : "Unoccupied");
