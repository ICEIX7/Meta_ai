import type { Plan, ToolInfo } from "@/lib/types";

export function fallbackPlan(goal = "NIVA command"): Plan {
  return {
    goal,
    reasoning: "Local fallback plan while backend is offline.",
    tasks: [
      {
        id: 1,
        title: "Context",
        description: "Read current state.",
        capability: "context",
        depends_on: [],
        priority: 1,
        status: "pending",
        actions: [],
      },
      {
        id: 2,
        title: "Plan",
        description: "Select capabilities.",
        capability: "planner",
        depends_on: [1],
        priority: 1,
        status: "pending",
        actions: [],
      },
      {
        id: 3,
        title: "Execute",
        description: "Run tools.",
        capability: "executor",
        depends_on: [2],
        priority: 1,
        status: "pending",
        actions: [],
      },
    ],
  };
}

export function fallbackTools(): ToolInfo[] {
  return [
    {
      name: "browser",
      capability: "browser",
      description: "Inspect browser tabs.",
      input_schema: { action: "string" },
    },
    {
      name: "desktop",
      capability: "desktop",
      description: "Inspect and control desktop apps.",
      input_schema: { action: "string" },
    },
    {
      name: "llm",
      capability: "llm",
      description: "Run text operations.",
      input_schema: { action: "string" },
    },
  ];
}

export function stringifyResponse(value: unknown) {
  if (typeof value === "string") {
    return value;
  }

  return JSON.stringify(value, null, 2);
}
