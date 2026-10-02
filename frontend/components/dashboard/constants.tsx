import {
  Brain,
  Gauge,
  GitBranch,
  MessageSquare,
  Play,
  Settings,
  Sparkles,
  Wrench,
} from "lucide-react";

export const quickCommands = [
  "Summarize active context",
  "Show current tools",
  "Plan browser task",
];

export const navSections = [
  { id: "chat", label: "Command", icon: MessageSquare },
  { id: "product", label: "System", icon: Gauge },
  { id: "runtime", label: "Control", icon: Sparkles },
  { id: "planner", label: "Plans", icon: Play },
  { id: "graph", label: "Activity", icon: GitBranch },
  { id: "tools", label: "Skills", icon: Wrench },
  { id: "memory", label: "Memory", icon: Brain },
  { id: "settings", label: "Settings", icon: Settings },
];
