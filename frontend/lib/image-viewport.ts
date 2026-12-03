export type ImageTransform = { scale: number; x: number; y: number };
export const initialImageTransform: ImageTransform = { scale: 1, x: 0, y: 0 };

export function constrainImage(value: ImageTransform): ImageTransform {
  const scale = Number.isFinite(value.scale) ? Math.max(1, Math.min(4, value.scale)) : 1;
  const limit = (scale - 1) / 2;
  const bound = (offset: number) => limit > 0 && Number.isFinite(offset) ? Math.max(-limit, Math.min(limit, offset)) : 0;
  return { scale, x: bound(value.x), y: bound(value.y) };
}

export function zoomImage(value: ImageTransform, scale: number, anchor = { x: 0, y: 0 }): ImageTransform {
  const current = constrainImage(value);
  const next = constrainImage({ ...current, scale }).scale;
  const ratio = next / current.scale;
  return constrainImage({ scale: next, x: anchor.x - (anchor.x - current.x) * ratio,
    y: anchor.y - (anchor.y - current.y) * ratio });
}
