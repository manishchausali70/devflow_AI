export const AGENT_OPTIONS = [
  {
    id: "research",
    name: "Research",
    description: "Find relevant information, compare evidence, and cite uncertainty.",
  },
  {
    id: "coding",
    name: "Coding",
    description: "Design and explain reliable software implementation approaches.",
  },
  {
    id: "planning",
    name: "Planning",
    description: "Turn goals into clear, ordered, verifiable steps.",
  },
  {
    id: "analysis",
    name: "Analysis",
    description: "Reason through a problem and explain the key findings.",
  },
  {
    id: "documentation",
    name: "Documentation",
    description: "Write concise, accurate technical documentation.",
  },
  {
    id: "testing",
    name: "Testing",
    description: "Identify meaningful test cases and edge conditions.",
  },
] as const;

export type AgentType = (typeof AGENT_OPTIONS)[number]["id"];
