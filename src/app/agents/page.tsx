"use client";

import { useEffect, useState, type FormEvent } from "react";
import AppShell from "@/components/workspace/app-shell";
import { api } from "@/lib/api";
import type { AgentDefinition, AgentResponse, OrchestrationResponse } from "@/lib/types";

export default function AgentsPage() {
  const [agents, setAgents] = useState<AgentDefinition[]>([]);
  const [agentType, setAgentType] = useState("research");
  const [task, setTask] = useState("");
  const [context, setContext] = useState("");
  const [output, setOutput] = useState("");
  const [orchestration, setOrchestration] = useState<OrchestrationResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get<AgentDefinition[]>("/agents")
      .then(setAgents)
      .catch((requestError: unknown) => setError(requestError instanceof Error ? requestError.message : "Could not load agents."));
  }, []);

  async function runSingle(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setOutput("");
    setOrchestration(null);
    try {
      const result = await api.post<AgentResponse>(`/agents/${agentType}/run`, { task, context });
      setOutput(result.output);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Agent run failed.");
    } finally {
      setBusy(false);
    }
  }

  async function runTeam(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setOutput("");
    setOrchestration(null);
    try {
      const result = await api.post<OrchestrationResponse>("/orchestration/run", { task, context });
      setOrchestration(result);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Orchestration failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="page-heading">
        <div><p className="eyebrow">SPECIALIST TEAM</p><h1>AI agents</h1><p className="muted">Run a focused specialist or coordinate a multi-step task.</p></div>
      </div>
      {error && <p className="notice notice-error" role="alert">{error}</p>}
      <section className="agent-grid">
        {agents.map((agent) => (
          <article className="panel agent-card" key={agent.id}>
            <span className="agent-icon">{agent.name.slice(0, 1)}</span>
            <h2>{agent.name}</h2>
            <p className="muted">{agent.description}</p>
          </article>
        ))}
      </section>
      <div className="content-grid agent-workspace-grid">
        <section className="panel">
          <div className="panel-heading"><div><p className="eyebrow">FOCUSED TASK</p><h2>Run one agent</h2></div></div>
          <form className="form-stack" onSubmit={(event) => void runSingle(event)}>
            <label>Specialist
              <select value={agentType} onChange={(event) => setAgentType(event.target.value)}>
                {agents.map((agent) => <option value={agent.id} key={agent.id}>{agent.name}</option>)}
              </select>
            </label>
            <label>Task<textarea required maxLength={10000} rows={4} value={task} onChange={(event) => setTask(event.target.value)} placeholder="What should the agent do?" /></label>
            <label>Context <span className="optional-label">Optional</span><textarea maxLength={30000} rows={3} value={context} onChange={(event) => setContext(event.target.value)} placeholder="Relevant project details" /></label>
            <button className="button button-primary" disabled={busy}>Run specialist</button>
          </form>
        </section>
        <section className="panel">
          <div className="panel-heading"><div><p className="eyebrow">COORDINATED WORK</p><h2>Orchestrate a task</h2></div></div>
          <p className="muted">Let the orchestrator break a goal into dependency-aware specialist tasks.</p>
          <form className="form-stack" onSubmit={(event) => void runTeam(event)}>
            <label>Task<textarea required maxLength={10000} rows={4} value={task} onChange={(event) => setTask(event.target.value)} placeholder="Describe the larger goal" /></label>
            <label>Context <span className="optional-label">Optional</span><textarea maxLength={30000} rows={3} value={context} onChange={(event) => setContext(event.target.value)} placeholder="Relevant background" /></label>
            <button className="button button-secondary" disabled={busy}>Coordinate agents</button>
          </form>
        </section>
      </div>
      {output && <section className="panel output-panel"><p className="eyebrow">AGENT OUTPUT</p><pre>{output}</pre></section>}
      {orchestration && (
        <section className="panel output-panel">
          <div className="panel-heading"><div><p className="eyebrow">ORCHESTRATION</p><h2>Plan and results</h2></div><span className={`status-pill status-${orchestration.status}`}>{orchestration.status}</span></div>
          <ol className="orchestration-list">
            {orchestration.steps.map((step) => (
              <li key={step.task_id}>
                <div><strong>{step.task_id} · {step.agent_type}</strong><span className={`status-pill status-${step.status}`}>{step.status}</span></div>
                {step.output && <p>{step.output}</p>}
                {step.error && <p className="notice notice-error">{step.error}</p>}
              </li>
            ))}
          </ol>
        </section>
      )}
    </AppShell>
  );
}
