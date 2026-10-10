function presenceDurationLabel(durationMs) {
  const value = Number(durationMs);
  const totalSeconds = Number.isFinite(value) ? Math.max(0, Math.floor(value / 1000)) : 0;
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  return [hours ? `${hours} ชั่วโมง` : "", minutes ? `${minutes} นาที` : "", `${seconds} วินาที`].filter(Boolean).join(" ");
}

module.exports = { presenceDurationLabel };
