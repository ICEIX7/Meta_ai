"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Minus, Plus, RotateCcw } from "lucide-react";
import { constrainImage, initialImageTransform, zoomImage, type ImageTransform } from "@/lib/image-viewport";

type Point = { x: number; y: number };
type Gesture = { image: ImageTransform; center: Point; distance: number };

export function RadarImageViewport({ children, label, expanded, onExpand }: {
  children: ReactNode; label: string; expanded: boolean; onExpand: () => void;
}) {
  const [image, setImage] = useState(initialImageTransform);
  const viewport = useRef<HTMLDivElement>(null);
  const points = useRef(new Map<number, Point>());
  const gesture = useRef<Gesture | null>(null);
  const moved = useRef(false);
  const [dragging, setDragging] = useState(false);
  const zoom = useCallback((factor: number) => setImage(current => zoomImage(current, current.scale * factor)), []);

  useEffect(() => {
    const element = viewport.current;
    if (!element) return;
    const wheel = (event: WheelEvent) => {
      // Do not trap ordinary chat scrolling outside the expanded viewer.
      if (!expanded && !event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      const rect = element.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const anchor = { x: (event.clientX - rect.left) / rect.width - .5, y: (event.clientY - rect.top) / rect.height - .5 };
      setImage(current => zoomImage(current, current.scale * Math.exp(-Math.max(-200, Math.min(200, event.deltaY)) * .005), anchor));
    };
    element.addEventListener("wheel", wheel, { passive: false });
    return () => element.removeEventListener("wheel", wheel);
  }, [expanded]);

  const begin = () => {
    const values = [...points.current.values()];
    if (!values.length) { gesture.current = null; setDragging(false); return; }
    const a = values[0], b = values[1] || a;
    gesture.current = { image, center: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }, distance: Math.hypot(a.x - b.x, a.y - b.y) };
  };

  return <>
    <div className="mb-2 flex items-center justify-end gap-2" role="group" aria-label="ซูมภาพเรดาร์">
      <button className="flex size-8 items-center justify-center border border-white/20 disabled:opacity-40" type="button" aria-label="ซูมออก" title="ซูมออก" disabled={image.scale <= 1} onClick={() => zoom(1 / 1.4)}><Minus size={18} /></button>
      <output aria-label="ระดับซูมภาพ" className="w-14 text-center text-sm tabular-nums">{Math.round(image.scale * 100)}%</output>
      <button className="flex size-8 items-center justify-center border border-white/20 disabled:opacity-40" type="button" aria-label="ซูมเข้า" title="ซูมเข้า" disabled={image.scale >= 4} onClick={() => zoom(1.4)}><Plus size={18} /></button>
      <button className="flex size-8 items-center justify-center border border-white/20 disabled:opacity-40" type="button" aria-label="คืนขนาดภาพ" title="คืนขนาดภาพ" disabled={image.scale === 1} onClick={() => setImage(initialImageTransform)}><RotateCcw size={18} /></button>
    </div>
    <div ref={viewport} role="region" tabIndex={0} aria-label={label}
      className="relative mx-auto aspect-square w-full overflow-hidden bg-neutral-800 outline-offset-2 focus-visible:outline-2 focus-visible:outline-emerald-400"
      style={{ maxWidth: expanded ? "min(100%, calc(90dvh - 270px))" : 680, touchAction: "none", cursor: image.scale > 1 ? dragging ? "grabbing" : "grab" : expanded ? "default" : "zoom-in" }}
      onClick={() => { if (!expanded && !moved.current) onExpand(); }}
      onDoubleClick={() => { if (expanded) setImage(current => current.scale > 1 ? initialImageTransform : zoomImage(current, 2)); }}
      onKeyDown={event => {
        if (["+", "=", "-", "0", "Enter", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(event.key)) event.preventDefault();
        if (event.key === "+" || event.key === "=") zoom(1.4);
        else if (event.key === "-") zoom(1 / 1.4);
        else if (event.key === "0") setImage(initialImageTransform);
        else if (event.key === "Enter" && !expanded) onExpand();
        else if (event.key.startsWith("Arrow")) setImage(current => constrainImage({ ...current,
          x: current.x + (event.key === "ArrowLeft" ? .1 : event.key === "ArrowRight" ? -.1 : 0),
          y: current.y + (event.key === "ArrowUp" ? .1 : event.key === "ArrowDown" ? -.1 : 0) }));
      }}
      onPointerDown={event => {
        if (event.button !== 0) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        if (!points.current.size) moved.current = false;
        points.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
        if (points.current.size > 1) moved.current = true;
        setDragging(true); begin();
      }}
      onPointerMove={event => {
        if (!points.current.has(event.pointerId) || !gesture.current) return;
        points.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
        const values = [...points.current.values()], a = values[0], b = values[1] || a;
        const center = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
        const rect = event.currentTarget.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const start = gesture.current;
        const dx = center.x - start.center.x, dy = center.y - start.center.y;
        if (Math.hypot(dx, dy) > 4) moved.current = true;
        const scale = values.length > 1 && start.distance > 0 ? start.image.scale * Math.hypot(a.x - b.x, a.y - b.y) / start.distance : start.image.scale;
        const next = zoomImage(start.image, scale, { x: (start.center.x - rect.left) / rect.width - .5, y: (start.center.y - rect.top) / rect.height - .5 });
        setImage(constrainImage({ ...next, x: next.x + dx / rect.width, y: next.y + dy / rect.height }));
      }}
      onPointerUp={event => { points.current.delete(event.pointerId); begin(); }}
      onPointerCancel={event => { moved.current = true; points.current.delete(event.pointerId); begin(); }}
      onLostPointerCapture={event => { if (points.current.delete(event.pointerId)) begin(); }}>
      <div className="absolute inset-0 select-none" data-radar-image-transform
        style={{ pointerEvents: "none", transformOrigin: "center", transform: `translate(${image.x * 100}%, ${image.y * 100}%) scale(${image.scale})` }}>
        {children}
      </div>
    </div>
  </>;
}
