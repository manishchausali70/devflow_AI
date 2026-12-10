"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/workspace/app-shell";
import { api } from "@/lib/api";
import type { Execution } from "@/lib/types";

const isTerminal = (status: string) =>
  status === "completed" || status === "failed" || status === "blocked";

export default function RunsPage() {
  const [runs, setRuns] = useState<Execution[]>([]);
  const [selected, setSelected] = useState<Execution | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadRuns = useCallback(async () => {
    try {
      setRuns(await api.get<Execution[]>("/executions/recent?limit=50"));
      setError("");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not load workflow runs.");
    }
  }, []);

  useEffect(() => {
    let active = true;
    api.get<Execution[]>("/executions/recent?limit=50")
      .then((data) => {
        if (active) setRuns(data);
      })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : "Could not load workflow runs.");
      });
    return () => {
      active = false;
    };
  }, []);

  async function inspectRun(executionId: string) {
    setError("");
    try {
      setSelected(await api.get<Execution>(`/executions/${executionId}`));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not load run details.");
    }
  }

  async function retryRun() {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      let run = await api.post<Execution>(`/executions/${selected.id}/retry`);
      setSelected(run);
      for (let attempt = 0; attempt < 60 && !isTerminal(run.status); attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 500));
        run = await api.get<Execution>(`/executions/${run.id}`);
        setSelected(run);
      }
      await loadRuns();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not retry this run.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="page-heading"><div><p className="eyebrow">EXECUTION HISTORY</p><h1>Workflow runs</h1><p className="muted">Inspect step status, outputs, and errors for your recent executions.</p></div></div>
      {error && <p className="notice notice-error" role="alert">{error}</p>}
      <section className="panel recent-panel">
        <div className="panel-heading"><div><p className="eyebrow">RECENT</p><h2>Runs</h2></div><button className="button button-quiet" onClick={() => void loadRuns()}>Refresh</button></div>
        {runs.length === 0 ? <p className="muted">No workflow runs yet. Start one from a project workflow.</p> : (
          <div className="table-scroll">
            <table className="data-table">
              <thead><tr><th>Workflow</th><th>Status</th><th>Created</th><th /></tr></thead>
              <tbody>
                {runs.map((run) => (
                  <tr key={run.id}>
                    <td><Link href={`/projects/${run.project_id}/workflows/${run.workflow_id}`}>{run.workflow_id.slice(0, 8)}</Link></td>
                    <td><span className={`status-pill status-${run.status}`}>{run.status}</span></td>
                    <td>{new Date(run.created_at).toLocaleString()}</td>
                    <td><button className="button button-quiet" onClick={() => void inspectRun(run.id)}>Inspect</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {selected && (
        <section className="panel recent-panel">
          <div className="panel-heading">
            <div><p className="eyebrow">RUN DETAILS</p><h2>{selected.workflow_id.slice(0, 8)}</h2></div>
            <div className="heading-actions">
              <span className={`status-pill status-${selected.status}`}>{selected.status}</span>
              <button className="button button-secondary" disabled={busy} onClick={() => void retryRun()}>{busy ? "Retrying…" : "Retry run"}</button>
            </div>
          </div>
          {selected.error && <p className="notice notice-error">{selected.error}</p>}
          {typeof selected.result?.output === "string" && <pre className="run-output">{selected.result.output}</pre>}
          {selected.steps.length === 0 ? <p className="muted">Steps are being queued…</p> : (
            <ul className="execution-steps">
              {selected.steps.map((step) => (
                <li key={step.id}>
                  <span><strong>{step.node_label}</strong><small>{step.agent_type} · {step.attempts} attempt(s)</small></span>
                  <span className={`status-pill status-${step.status}`}>{step.status}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </AppShell>
  );
}
