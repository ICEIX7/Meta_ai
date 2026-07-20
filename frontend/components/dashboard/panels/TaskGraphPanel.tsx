"use client";

import { useMemo } from "react";
import { GitBranch } from "lucide-react";
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { fallbackPlan } from "@/components/dashboard/fallbacks";
import { useDashboardStore } from "@/lib/store";

export function TaskGraphPanel() {
  const plan = useDashboardStore((state) => state.plan) || fallbackPlan();
  const nodes = useMemo<Node[]>(() => {
    return plan.tasks.map((task, index) => ({
      id: String(task.id),
      position: {
        x: index * 230,
        y: index % 2 === 0 ? 80 : 220,
      },
      data: {
        label: (
          <div className="grid gap-1 text-left">
            <strong>{task.title}</strong>
            <span className="text-xs text-muted-foreground">{task.capability}</span>
          </div>
        ),
      },
      type: "default",
    }));
  }, [plan]);

  const edges = useMemo<Edge[]>(() => {
    return plan.tasks.flatMap((task) =>
      task.depends_on.map((dependency) => ({
        id: `${dependency}-${task.id}`,
        source: String(dependency),
        target: String(task.id),
        animated: true,
        markerEnd: {
          type: MarkerType.ArrowClosed,
        },
      })),
    );
  }, [plan]);

  return (
    <Card id="graph" className="border-border bg-card/80">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <GitBranch className="size-5 text-primary" />
          Task Graph
        </CardTitle>
        <CardDescription>{plan.goal}</CardDescription>
        <CardAction>
          <Badge variant="outline">{plan.tasks.length} tasks</Badge>
        </CardAction>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="grid gap-3 rounded-lg border border-primary/15 bg-primary/5 p-4 text-sm leading-6 text-muted-foreground md:grid-cols-3">
          <div>
            <strong className="block text-foreground">What it is</strong>
            Task Graph คือแผนงานที่ NIVA แตกจากคำสั่งใหญ่เป็นงานย่อยก่อนลงมือทำจริง
          </div>
          <div>
            <strong className="block text-foreground">Why it matters</strong>
            ใช้ดูว่า task ไหนต้องทำก่อน หลัง หรือรอผลจาก task อื่น เพื่อลดการ execute มั่ว
          </div>
          <div>
            <strong className="block text-foreground">Where approval fits</strong>
            งานที่เสี่ยง เช่น browser/desktop action จะถูกผูกกับ checkpoint ก่อนรัน
          </div>
        </div>
        <div className="h-[420px] overflow-hidden rounded-xl border border-border bg-background">
          <ReactFlow edges={edges} fitView nodes={nodes}>
            <Background />
            <MiniMap />
            <Controls />
          </ReactFlow>
        </div>
      </CardContent>
    </Card>
  );
}
