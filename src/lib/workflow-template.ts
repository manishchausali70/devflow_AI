import type { WorkflowNode } from "@/lib/types";

export interface WorkflowTemplate {
  name: string;
  description: string;
  nodes: WorkflowNode[];
  edges: Array<{ source: string; target: string }>;
}

export function createDevelopmentWorkflowTemplate(): WorkflowTemplate {
  const nodeIds = Array.from({ length: 8 }, () => crypto.randomUUID());
  const nodes: WorkflowNode[] = [
    {
      id: nodeIds[0],
      kind: "trigger",
      label: "Project request",
      position: { x: 260, y: 20 },
      config: {},
    },
    {
      id: nodeIds[1],
      kind: "agent",
      label: "Requirements & plan",
      position: { x: 340, y: 150 },
      config: {
        agent_type: "planning",
        task: "Turn the project request into clear requirements. Identify users, user stories, core features, constraints, assumptions, and measurable acceptance criteria. Present an ordered implementation plan and call out any unanswered questions.",
      },
    },
    {
      id: nodeIds[2],
      kind: "agent",
      label: "Architecture & design",
      position: { x: 190, y: 280 },
      config: {
        agent_type: "analysis",
        task: "Use the requirements and plan to explain the system architecture. Identify the frontend, backend, data storage, API contracts, key data models, security boundaries, and how the parts communicate. Include a proposed project file tree and explain the main design choices.",
      },
    },
    {
      id: nodeIds[3],
      kind: "agent",
      label: "Frontend implementation",
      position: { x: 340, y: 410 },
      config: {
        agent_type: "coding",
        task: "Implement the frontend from the agreed requirements and architecture. Provide a clear file tree and complete contents for every required frontend file, including views, navigation, forms, validation, loading and error states, and API integration. Keep the frontend consistent with the backend contract.",
      },
    },
    {
      id: nodeIds[4],
      kind: "agent",
      label: "Backend & data",
      position: { x: 190, y: 540 },
      config: {
        agent_type: "coding",
        task: "Implement the backend and data layer from the agreed requirements and architecture. Provide a clear file tree and complete contents for every required backend, API, data model, configuration, and migration file. Include input validation, error handling, and safe environment-variable setup; keep API contracts consistent with the frontend.",
      },
    },
    {
      id: nodeIds[5],
      kind: "agent",
      label: "Integration & testing",
      position: { x: 340, y: 670 },
      config: {
        agent_type: "testing",
        task: "Review the proposed frontend/backend integration against the requirements and API contracts. Identify gaps and edge cases, then provide focused unit, integration, and end-to-end test files with commands to run them. Do not claim tests were executed unless execution evidence is provided.",
      },
    },
    {
      id: nodeIds[6],
      kind: "agent",
      label: "Documentation & setup",
      position: { x: 190, y: 800 },
      config: {
        agent_type: "documentation",
        task: "Write the project README and setup guide based on the implementation plan and preceding outputs. Document prerequisites, environment variable names without secret values, install and run commands, frontend/backend configuration, API usage, and test commands.",
      },
    },
    {
      id: nodeIds[7],
      kind: "output",
      label: "Complete project delivery",
      position: { x: 340, y: 930 },
      config: {},
    },
  ];

  return {
    name: "Full-stack development flow",
    description: "A guided path from project requirements through design, implementation, testing, and delivery.",
    nodes,
    edges: nodeIds.slice(0, -1).map((source, index) => ({
      source,
      target: nodeIds[index + 1],
    })),
  };
}
