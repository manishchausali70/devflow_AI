export interface User {
  id: string;
  email: string;
  name: string;
}

export interface Project {
  id: string;
  name: string;
  description: string;
  color: string;
  created_at: string;
  updated_at: string;
  workflow_count: number;
  execution_count: number;
  document_count: number;
}

export interface WorkflowNode {
  id: string;
  kind: "trigger" | "agent" | "output" | "note";
  label: string;
  position: { x: number; y: number };
  config: Record<string, unknown>;
}

export interface WorkflowEdge {
  id: string;
  source: string;
  target: string;
  source_handle: string | null;
  target_handle: string | null;
}

export interface Workflow {
  id: string;
  project_id: string;
  name: string;
  description: string;
  nodes: WorkflowNode[];
  edges: WorkflowEdge[];
}

export interface Activity {
  id: string;
  action: string;
  summary: string;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  content_type: string;
  status: string;
  created_at: string;
  character_count: number;
}

export interface KnowledgeSearchResult {
  document_id: string;
  filename: string;
  excerpt: string;
  score: number;
}

export interface Execution {
  id: string;
  project_id: string;
  workflow_id: string;
  status: string;
  input: Record<string, unknown>;
  result: Record<string, unknown> | null;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  steps: Array<{
    id: string;
    node_id: string | null;
    node_label: string;
    agent_type: string;
    status: string;
    input: Record<string, unknown>;
    result: Record<string, unknown> | null;
    error: string | null;
    attempts: number;
    started_at: string | null;
    completed_at: string | null;
    log: string;
  }>;
}

export interface Analytics {
  project_count: number;
  workflow_count: number;
  document_count: number;
  total_runs: number;
  completed_runs: number;
  failed_runs: number;
  queued_runs: number;
  running_runs: number;
  success_rate: number | null;
  average_duration_seconds: number | null;
}

export interface AgentDefinition {
  id: string;
  name: string;
  description: string;
}

export interface AgentResponse {
  agent_type: string;
  output: string;
  model: string;
}

export interface OrchestrationResponse {
  status: "completed" | "failed";
  plan: {
    tasks: Array<{
      id: string;
      agent_type: string;
      task: string;
      depends_on: string[];
    }>;
  };
  steps: Array<{
    task_id: string;
    agent_type: string;
    status: "completed" | "failed" | "blocked";
    output: string | null;
    error: string | null;
  }>;
}
