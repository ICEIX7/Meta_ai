"use client";

import { cn } from "@/lib/utils";

export function NivaMark({ className }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={cn("niva-logo-mark size-8", className)}
      fill="none"
      viewBox="0 0 48 48"
      xmlns="http://www.w3.org/2000/svg"
    >
      <rect className="fill-primary" height="44" rx="14" width="44" x="2" y="2" />
      <path
        className="fill-white"
        d="M31.8 10.8c.9-.2 1.8.5 1.7 1.4-.4 7.9-3.1 14.4-8 19.4-3.5 3.5-8 5.3-13.6 5.4-.9 0-1.5-.8-1.2-1.7 1.7-5.3 4.4-10 8.1-13.9 3.6-3.9 7.9-7.4 13-10.6Z"
      />
      <path
        className="stroke-primary"
        d="M16 32c3.8-4.2 8.2-7.9 13.2-11.1"
        strokeLinecap="round"
        strokeWidth="3"
      />
      <circle className="fill-emerald-100" cx="34" cy="34" r="4" />
    </svg>
  );
}

export function NivaLogo({ className, markOnly = false }: { className?: string; markOnly?: boolean }) {
  return (
    <div className={cn("flex items-center gap-3", className)}>
      <NivaMark />
      {!markOnly && (
        <div className="leading-none">
          <div className="text-xl font-black tracking-normal">NIVA</div>
          <div className="text-[10px] font-semibold uppercase tracking-[0.22em] text-primary/70">local ai</div>
        </div>
      )}
    </div>
  );
}
