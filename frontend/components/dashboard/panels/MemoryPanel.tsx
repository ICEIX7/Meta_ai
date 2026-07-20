"use client";

import { Brain } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { useDashboardStore } from "@/lib/store";

export function MemoryPanel() {
  const memory = useDashboardStore((state) => state.memory);
  const history = memory?.history || [];
  const longTerm = memory?.long_term || [];

  return (
    <Card id="memory" className="border-border bg-card/80">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Brain className="size-5 text-primary" />
          Memory Viewer
        </CardTitle>
        <CardDescription>Short-term conversation context and long-term notes.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4 md:grid-cols-2">
        <MemoryList
          empty="No conversation memory yet."
          items={history.map((item, index) => ({
            content: item.content,
            title: `${index + 1}. ${item.role}`,
          }))}
          title="Conversation"
        />
        <MemoryList
          empty="No long-term memory yet."
          items={longTerm.map((item) => ({
            content: item.content,
            title: `#${item.id} ${item.tags.join(", ") || "memory"}`,
          }))}
          title="Long-term"
        />
      </CardContent>
    </Card>
  );
}

function MemoryList({
  empty,
  items,
  title,
}: {
  empty: string;
  items: { title: string; content: string }[];
  title: string;
}) {
  return (
    <div className="rounded-xl border border-border bg-background/50">
      <div className="border-b border-border px-4 py-3 font-medium">{title}</div>
      <ScrollArea className="h-64 p-4">
        <div className="grid gap-3 pr-3">
          {items.length ? (
            items.map((item) => (
              <div className="rounded-lg border border-border bg-card p-3" key={`${item.title}-${item.content}`}>
                <strong className="text-sm">{item.title}</strong>
                <p className="mt-1 text-sm leading-6 text-muted-foreground">{item.content}</p>
              </div>
            ))
          ) : (
            <p className="text-sm text-muted-foreground">{empty}</p>
          )}
        </div>
      </ScrollArea>
    </div>
  );
}
