"use client";

import { FormEvent, useState } from "react";
import { Loader2, Play } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { fallbackPlan } from "@/components/dashboard/fallbacks";
import { previewPlan } from "@/lib/api";
import { useDashboardStore } from "@/lib/store";
import type { PlanTask } from "@/lib/types";

export function PlannerPanel() {
  const plan = useDashboardStore((state) => state.plan) || fallbackPlan();
  const setPlan = useDashboardStore((state) => state.setPlan);
  const [command, setCommand] = useState(plan.goal);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    try {
      setPlan(await previewPlan(command));
    } catch {
      setPlan(fallbackPlan(command));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card id="planner" className="border-border bg-card/80">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Play className="size-5 text-primary" />
          Planner View
        </CardTitle>
        <CardDescription>Preview task breakdowns before execution.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <form className="grid gap-2 sm:grid-cols-[1fr_auto]" onSubmit={submit}>
          <Input onChange={(event) => setCommand(event.target.value)} value={command} />
          <Button disabled={loading} type="submit">
            {loading ? <Loader2 className="size-4 animate-spin" /> : <Play className="size-4" />}
            Preview
          </Button>
        </form>
        <ScrollArea className="h-[378px] pr-3">
          <div className="grid gap-3">
            {plan.tasks.map((task) => (
              <PlannerTask task={task} key={task.id} />
            ))}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  );
}

function PlannerTask({ task }: { task: PlanTask }) {
  return (
    <div className="grid grid-cols-[38px_1fr] gap-3 rounded-xl border border-border bg-background/50 p-3">
      <div className="grid size-9 place-items-center rounded-lg bg-primary/10 text-sm font-semibold text-primary">
        {task.id}
      </div>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <strong>{task.title}</strong>
          <Badge variant="secondary">{task.capability}</Badge>
        </div>
        <p className="mt-1 text-sm leading-6 text-muted-foreground">{task.description}</p>
      </div>
    </div>
  );
}
