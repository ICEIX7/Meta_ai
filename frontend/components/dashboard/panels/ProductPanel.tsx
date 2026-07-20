"use client";

import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  CircleDashed,
  Gauge,
  Loader2,
  RefreshCcw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getProductReadiness } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { ProductReadiness, ProductReadinessCheck } from "@/lib/types";

type ProductPanelProps = {
  refresh: () => void;
};

export function ProductPanel({ refresh }: ProductPanelProps) {
  const [readiness, setReadiness] = useState<ProductReadiness | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setBusy(true);
    setError(null);
    try {
      setReadiness(await getProductReadiness());
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load product readiness.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    queueMicrotask(() => {
      void load();
    });
  }, []);

  const groupedChecks = useMemo(() => {
    const checks = readiness?.checks || [];
    return {
      ready: checks.filter((check) => check.status === "ready"),
      partial: checks.filter((check) => check.status === "partial"),
      blocked: checks.filter((check) => check.status !== "ready" && check.status !== "partial"),
    };
  }, [readiness]);

  return (
    <div className="grid gap-4">
      <Card className="overflow-hidden">
        <CardHeader className="grid gap-4 border-b border-border bg-[radial-gradient(circle_at_92%_0%,rgba(34,197,94,0.16),transparent_32%),linear-gradient(135deg,#ffffff,#f1fff6)] md:grid-cols-[minmax(0,1fr)_auto]">
          <div>
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <Badge variant="outline" className="border-primary/30 bg-white/80 text-primary">
                Product readiness
              </Badge>
              {readiness ? <Badge>{readiness.stage}</Badge> : null}
            </div>
            <CardTitle className="text-3xl font-black text-[#0b2f21]">Launch Center</CardTitle>
            <CardDescription className="mt-2 max-w-3xl">
              Setup, reliability, model capability, permission safety, browser automation, and desktop readiness in one place.
            </CardDescription>
          </div>
          <div className="flex items-start gap-2">
            <Button
              variant="outline"
              onClick={() => {
                refresh();
                void load();
              }}
              type="button"
            >
              {busy ? <Loader2 className="size-4 animate-spin" /> : <RefreshCcw className="size-4" />}
              Refresh
            </Button>
          </div>
        </CardHeader>
        <CardContent className="grid gap-4 p-4">
          {error ? (
            <div className="rounded-lg border border-destructive/20 bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </div>
          ) : null}

          <div className="grid gap-3 md:grid-cols-[260px_minmax(0,1fr)]">
            <div className="rounded-xl border border-primary/20 bg-primary/10 p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-primary">
                <Gauge className="size-4" />
                Product score
              </div>
              <div className="mt-3 text-5xl font-black text-[#0b2f21]">{readiness?.score ?? "--"}%</div>
              <div className="mt-2 text-sm text-muted-foreground">
                {readiness?.stage || "Checking readiness..."}
              </div>
            </div>

            <div className="grid gap-3 md:grid-cols-3">
              <MetricCard label="Ready" value={String(groupedChecks.ready.length)} tone="ready" />
              <MetricCard label="Partial" value={String(groupedChecks.partial.length)} tone="partial" />
              <MetricCard label="Needs Work" value={String(groupedChecks.blocked.length)} tone="blocked" />
            </div>
          </div>

          {readiness ? (
            <div className="grid gap-3 rounded-xl border border-border bg-card/70 p-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
              <div>
                <div className="flex items-center gap-2 font-semibold">
                  <Sparkles className="size-4 text-primary" />
                  Runtime route
                </div>
                <div className="mt-3 grid gap-2 text-sm text-muted-foreground">
                  <div>Provider: <strong className="text-foreground">{readiness.runtime.provider}</strong></div>
                  <div>Profile: <strong className="text-foreground">{readiness.runtime.profile}</strong></div>
                  <div>Model: <strong className="text-foreground">{readiness.runtime.model}</strong></div>
                  <div>Vision: <strong className={readiness.runtime.vision_ready ? "text-primary" : "text-amber-700"}>{readiness.runtime.vision_ready ? "ready" : "not ready"}</strong></div>
                </div>
              </div>
              <div>
                <div className="flex items-center gap-2 font-semibold">
                  <ShieldCheck className="size-4 text-primary" />
                  Capabilities
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {readiness.runtime.capabilities.map((capability) => (
                    <Badge key={capability} variant="outline" className="bg-white/80">
                      {capability}
                    </Badge>
                  ))}
                </div>
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <section className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_360px]">
        <Card>
          <CardHeader>
            <CardTitle>Setup Checklist</CardTitle>
            <CardDescription>What is ready now and what still needs product hardening.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-2">
            {(readiness?.checks || []).map((check) => (
              <ReadinessRow check={check} key={check.key} />
            ))}
            {busy && !readiness ? (
              <div className="flex items-center gap-2 rounded-lg border border-border p-3 text-sm text-muted-foreground">
                <Loader2 className="size-4 animate-spin" />
                Loading product readiness...
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Next Actions</CardTitle>
            <CardDescription>Highest leverage steps before calling this a real product.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-2">
            {(readiness?.recommendations || []).map((item, index) => (
              <div className="rounded-lg border border-border bg-background/70 p-3 text-sm leading-5" key={`${item}-${index}`}>
                <span className="mr-2 font-semibold text-primary">{index + 1}.</span>
                {item}
              </div>
            ))}
          </CardContent>
        </Card>
      </section>
    </div>
  );
}

function MetricCard({ label, value, tone }: { label: string; value: string; tone: "ready" | "partial" | "blocked" }) {
  return (
    <div
      className={cn(
        "rounded-xl border p-4",
        tone === "ready" && "border-primary/20 bg-primary/10",
        tone === "partial" && "border-amber-400/30 bg-amber-50",
        tone === "blocked" && "border-destructive/20 bg-destructive/10",
      )}
    >
      <div className="text-sm font-semibold text-muted-foreground">{label}</div>
      <div className="mt-2 text-3xl font-black text-[#0b2f21]">{value}</div>
    </div>
  );
}

function ReadinessRow({ check }: { check: ProductReadinessCheck }) {
  const Icon = check.status === "ready" ? CheckCircle2 : check.status === "partial" ? CircleDashed : AlertTriangle;
  return (
    <div className="grid gap-3 rounded-lg border border-border bg-card/70 p-3 md:grid-cols-[220px_minmax(0,1fr)]">
      <div className="flex items-center gap-2 font-semibold">
        <Icon
          className={cn(
            "size-4",
            check.status === "ready" && "text-primary",
            check.status === "partial" && "text-amber-600",
            check.status !== "ready" && check.status !== "partial" && "text-destructive",
          )}
        />
        {check.label}
      </div>
      <div className="grid gap-1 text-sm">
        <div className="text-foreground">{check.detail}</div>
        <div className="text-muted-foreground">{check.next_step}</div>
      </div>
    </div>
  );
}
