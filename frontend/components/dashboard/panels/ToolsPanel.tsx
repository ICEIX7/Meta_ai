"use client";

import { useState } from "react";
import { RefreshCcw, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { fallbackTools } from "@/components/dashboard/fallbacks";
import { useDashboardStore } from "@/lib/store";
import type { ToolInfo } from "@/lib/types";

export function ToolsPanel({ refresh }: { refresh: () => Promise<void> }) {
  const tools = useDashboardStore((state) => state.tools);
  const [filter, setFilter] = useState("");
  const filteredTools = (tools?.tools || fallbackTools()).filter((tool) => {
    const query = `${tool.name} ${tool.capability} ${tool.description}`.toLowerCase();
    return query.includes(filter.toLowerCase());
  });

  return (
    <Card id="tools" className="border-border bg-card/80">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Wrench className="size-5 text-primary" />
          Tool Monitor
        </CardTitle>
        <CardDescription>Registry capabilities callable through the backend.</CardDescription>
        <CardAction>
          <Button variant="outline" size="sm" onClick={refresh} type="button">
            <RefreshCcw className="size-4" />
            Refresh
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent className="grid gap-3">
        <Input onChange={(event) => setFilter(event.target.value)} placeholder="Filter tools..." value={filter} />
        <ScrollArea className="h-[354px] rounded-xl border border-border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Tool</TableHead>
                <TableHead>Capability</TableHead>
                <TableHead>Description</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filteredTools.map((tool) => (
                <ToolRow key={tool.name} tool={tool} />
              ))}
            </TableBody>
          </Table>
        </ScrollArea>
      </CardContent>
    </Card>
  );
}

function ToolRow({ tool }: { tool: ToolInfo }) {
  return (
    <TableRow>
      <TableCell>
        <Badge variant="outline" className="font-mono">
          {tool.name}
        </Badge>
      </TableCell>
      <TableCell>{tool.capability}</TableCell>
      <TableCell className="text-muted-foreground">{tool.description || "-"}</TableCell>
    </TableRow>
  );
}
