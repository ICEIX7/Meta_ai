function thaiMovementDirection(u, v) {
  const eastward = Number(u);
  const northward = Number(v);
  if (!Number.isFinite(eastward) || !Number.isFinite(northward)) return null;
  const speedMs = Math.hypot(eastward, northward);
  if (speedMs < 0.3) return { direction: "แทบไม่เคลื่อนที่", speedKmh: speedMs * 3.6, bearing: null };
  const bearing = (Math.atan2(eastward, northward) * 180 / Math.PI + 360) % 360;
  const directions = [
    "ทิศเหนือ", "ทิศตะวันออกเฉียงเหนือ", "ทิศตะวันออก", "ทิศตะวันออกเฉียงใต้",
    "ทิศใต้", "ทิศตะวันตกเฉียงใต้", "ทิศตะวันตก", "ทิศตะวันตกเฉียงเหนือ",
  ];
  return { direction: directions[Math.round(bearing / 45) % 8], speedKmh: speedMs * 3.6, bearing };
}

function cloudMotionFromWind(payload, index) {
  if (!Number.isInteger(index) || index < 0) return null;
  const layers = [
    { name: "เมฆต่ำ", cover: Number(payload?.["lclouds-surface"]?.[index] || 0), level: "850h" },
    { name: "เมฆระดับกลาง", cover: Number(payload?.["mclouds-surface"]?.[index] || 0), level: "700h" },
    { name: "เมฆสูง", cover: Number(payload?.["hclouds-surface"]?.[index] || 0), level: "500h" },
  ].sort((a, b) => b.cover - a.cover);
  const selected = layers[0];
  if (!selected || selected.cover < 10) return null;
  for (const level of [selected.level, "surface"]) {
    const motion = thaiMovementDirection(
      payload?.[`wind_u-${level}`]?.[index],
      payload?.[`wind_v-${level}`]?.[index],
    );
    if (motion) return { ...motion, layer: selected.name, level, cloudCover: selected.cover };
  }
  return null;
}

module.exports = { thaiMovementDirection, cloudMotionFromWind };
