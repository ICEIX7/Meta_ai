import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function SummaryCard({
  icon: Icon,
  label,
  value,
  tone,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: string;
  tone?: "online" | "warning";
}) {
  return (
    <Card className="border-primary/10 bg-card/90 shadow-sm shadow-emerald-950/5">
      <CardContent className="flex items-center gap-4 pt-0">
        <div
          className={cn(
            "grid size-11 place-items-center rounded-xl border",
            tone === "online"
              ? "border-emerald-600/30 bg-emerald-500/10 text-emerald-700"
              : tone === "warning"
                ? "border-destructive/30 bg-destructive/10 text-destructive"
                : "border-primary/25 bg-primary/10 text-primary",
          )}
        >
          <Icon className="size-5" />
        </div>
        <div>
          <div className="text-xs font-semibold uppercase text-muted-foreground">{label}</div>
          <div className="text-2xl font-semibold">{value}</div>
        </div>
      </CardContent>
    </Card>
  );
}

export function StatusPill({
  icon: Icon,
  label,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
}) {
  return (
    <div className="flex min-h-10 items-center justify-center gap-2 rounded-lg border border-border bg-background/50 px-3 text-sm text-muted-foreground">
      <Icon className="size-4" />
      {label}
    </div>
  );
}
