"use client";

import { BrainCircuit, Eye, MousePointerClick, Route, ShieldCheck, Sparkles, TerminalSquare } from "lucide-react";
import { NivaMark } from "@/components/brand/NivaLogo";

const modules = [
  { icon: Eye, label: "Observe", value: "active screen" },
  { icon: Route, label: "Plan", value: "task graph" },
  { icon: ShieldCheck, label: "Approve", value: "checkpoint" },
  { icon: MousePointerClick, label: "Execute", value: "browser action" },
];

const timeline = [
  "Read page context",
  "Match capability",
  "Ask approval",
  "Run action",
];

export function NivaCommandScene() {
  return (
    <div className="niva-ai-scene" aria-label="NIVA automation preview">
      <div className="niva-scene-header">
        <div>
          <span className="niva-live-label">
            <Sparkles className="size-3.5" />
            Live command intelligence
          </span>
          <h2>NIVA watches, plans, and acts with approval.</h2>
        </div>
        <span className="niva-model-chip">Ollama / OpenAI / Gemini</span>
      </div>

      <div className="niva-intel-stage">
        <div className="niva-flow-lines" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>

        <div className="niva-core-console">
          <div className="niva-core-mark">
            <NivaMark className="size-11" />
          </div>
          <div>
            <strong>NIVA Core</strong>
            <span>observing active context</span>
          </div>
        </div>

        {modules.map(({ icon: Icon, label, value }, index) => (
          <div className={`niva-module niva-module-${index + 1}`} key={label}>
            <Icon className="size-4" />
            <div>
              <strong>{label}</strong>
              <span>{value}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="niva-command-panel">
        <div className="niva-command-line">
          <TerminalSquare className="size-4" />
          <span>“Open the current dashboard and summarize blockers.”</span>
        </div>
        <div className="niva-timeline">
          {timeline.map((item, index) => (
            <div className="niva-timeline-step" key={item}>
              <span>{index + 1}</span>
              {item}
            </div>
          ))}
        </div>
        <div className="niva-confidence">
          <BrainCircuit className="size-4" />
          <span>confidence routed through local memory + checkpoint policy</span>
        </div>
      </div>
    </div>
  );
}
