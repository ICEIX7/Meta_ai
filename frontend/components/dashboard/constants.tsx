import {
  Brain,
  Gauge,
  GitBranch,
  MessageSquare,
  Play,
  Sparkles,
  Wrench,
} from "lucide-react";

export const quickCommands = [
  "Summarize active context",
  "Show current tools",
  "Plan browser task",
];

export const navSections = [
  { id: "chat", label: "Chat", icon: MessageSquare },
  { id: "product", label: "Product", icon: Gauge },
  { id: "runtime", label: "Control Center", icon: Sparkles },
  { id: "planner", label: "Planner", icon: Play },
  { id: "graph", label: "Task Graph", icon: GitBranch },
  { id: "tools", label: "Tools", icon: Wrench },
  { id: "memory", label: "Memory", icon: Brain },
];
