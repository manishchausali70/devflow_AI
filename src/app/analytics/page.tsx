"use client";

import { useEffect, useState } from "react";
import AppShell from "@/components/workspace/app-shell";
import { api } from "@/lib/api";
import type { Analytics, Execution } from "@/lib/types";

export default function AnalyticsPage() {
  const [overview, setOverview] = useState<Analytics | null>(null);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api.get<Analytics>("/analytics/overview"),
      api.get<Execution[]>("/executions/recent?limit=50"),
    ])
      .then(([data, recent]) => {
        setOverview(data);
        setExecutions(recent);
      })
      .catch((requestError: unknown) => setError(requestError instanceof Error ? requestError.message : "Could not load analytics."));
  }, []);

  const metrics = overview
    ? [
        ["Total runs", overview.total_runs],
        ["Completed", overview.completed_runs],
        ["Failed", overview.failed_runs],
        ["In progress", overview.running_runs + overview.queued_runs],
        ["Success rate", overview.success_rate === null ? "—" : `${overview.success_rate.toFixed(1)}%`],
        ["Average duration", overview.average_duration_seconds === null ? "—" : `${overview.average_duration_seconds.toFixed(1)}s`],
      ]
    : [];

  return (
    <AppShell>
      <div className="page-heading"><div><p className="eyebrow">PERFORMANCE</p><h1>Analytics</h1><p className="muted">A clear view of your projects and workflow activity.</p></div></div>
      {error && <p className="notice notice-error" role="alert">{error}</p>}
      <section className="metric-grid analytics-metrics">
        {metrics.map(([label, value]) => <article className="metric-card" key={label}><span className="muted">{label}</span><strong>{value}</strong></article>)}
      </section>
      <section className="panel recent-panel">
        <div className="panel-heading"><div><p className="eyebrow">RUN HISTORY</p><h2>Recent workflow executions</h2></div></div>
        {executions.length === 0 ? <p className="muted">No workflow executions yet.</p> : (
          <div className="table-scroll">
            <table className="data-table">
              <thead><tr><th>Workflow</th><th>Status</th><th>Started</th><th>Duration</th></tr></thead>
              <tbody>
                {executions.map((execution) => {
                  const duration =
                    execution.started_at && execution.completed_at
                      ? `${((new Date(execution.completed_at).getTime() - new Date(execution.started_at).getTime()) / 1000).toFixed(1)}s`
                      : "—";
                  return (
                    <tr key={execution.id}>
                      <td>{execution.workflow_id.slice(0, 8)}</td>
                      <td><span className={`status-pill status-${execution.status}`}>{execution.status}</span></td>
                      <td>{new Date(execution.created_at).toLocaleString()}</td>
                      <td>{duration}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </AppShell>
  );
}
