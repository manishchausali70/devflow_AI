"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import AppShell from "@/components/workspace/app-shell";
import { api } from "@/lib/api";
import type { Analytics, Execution, Project } from "@/lib/types";

export default function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [recent, setRecent] = useState<Execution[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [projectList, overview, executions] = await Promise.all([
        api.get<Project[]>("/projects"),
        api.get<Analytics>("/analytics/overview"),
        api.get<Execution[]>("/executions/recent?limit=6"),
      ]);
      setProjects(projectList);
      setAnalytics(overview);
      setRecent(executions);
      setError("");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not load workspace.");
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<Project[]>("/projects"),
      api.get<Analytics>("/analytics/overview"),
      api.get<Execution[]>("/executions/recent?limit=6"),
    ])
      .then(([projectList, overview, executions]) => {
        if (!active) return;
        setProjects(projectList);
        setAnalytics(overview);
        setRecent(executions);
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError instanceof Error ? requestError.message : "Could not load workspace.");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post<Project>("/projects", { name, description });
      setName("");
      setDescription("");
      await load();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not create project.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="page-heading">
        <div>
          <p className="eyebrow">OVERVIEW</p>
          <h1>Your workspace</h1>
          <p className="muted">Bring projects, workflows, and specialist agents together.</p>
        </div>
        <Link className="button button-secondary" href="/agents">Explore AI agents</Link>
      </div>

      {error && <p className="notice notice-error" role="alert">{error}</p>}

      <section className="metric-grid" aria-label="Workspace overview">
        {[
          ["Projects", analytics?.project_count ?? "—"],
          ["Workflows", analytics?.workflow_count ?? "—"],
          ["Runs", analytics?.total_runs ?? "—"],
          ["Knowledge files", analytics?.document_count ?? "—"],
        ].map(([label, value]) => (
          <article className="metric-card" key={label}>
            <span className="muted">{label}</span>
            <strong>{value}</strong>
          </article>
        ))}
      </section>

      <div className="content-grid">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">PROJECTS</p>
              <h2>Recent projects</h2>
            </div>
            <span className="panel-count">{projects.length}</span>
          </div>
          {projects.length === 0 ? (
            <div className="empty-state">
              <h3>A home for your next idea</h3>
              <p className="muted">Create a project to keep its workflows, documents, and results together.</p>
            </div>
          ) : (
            <div className="project-list">
              {projects.map((project) => (
                <Link
                  className="project-row"
                  href={`/projects/${project.id}`}
                  key={project.id}
                >
                  <span className={`project-mark project-mark-${project.color}`}>D</span>
                  <span className="project-row-copy">
                    <strong>{project.name}</strong>
                    <span className="muted">{project.description || "No description yet"}</span>
                  </span>
                  <span className="project-row-meta">
                    {project.workflow_count} workflows
                  </span>
                </Link>
              ))}
            </div>
          )}
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">QUICK START</p>
              <h2>Create a project</h2>
            </div>
          </div>
          <form className="form-stack" onSubmit={(event) => void createProject(event)}>
            <label>
              Project name
              <input
                required
                maxLength={160}
                placeholder="e.g. Product launch"
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <label>
              Description <span className="optional-label">Optional</span>
              <textarea
                rows={3}
                maxLength={5000}
                placeholder="What are you working on?"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </label>
            <button className="button button-primary" disabled={busy}>
              {busy ? "Creating…" : "Create project"}
            </button>
          </form>
        </section>
      </div>

      <section className="panel recent-panel">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">ACTIVITY</p>
            <h2>Recent workflow runs</h2>
          </div>
          <Link className="text-link" href="/analytics">View analytics</Link>
        </div>
        {recent.length === 0 ? (
          <p className="muted">Workflow runs will appear here after you execute a workflow.</p>
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr><th>Workflow run</th><th>Status</th><th>Created</th></tr>
              </thead>
              <tbody>
                {recent.map((execution) => (
                  <tr key={execution.id}>
                    <td><Link href={`/projects/${execution.project_id}`}>{execution.workflow_id.slice(0, 8)}</Link></td>
                    <td><span className={`status-pill status-${execution.status}`}>{execution.status}</span></td>
                    <td>{new Date(execution.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </AppShell>
  );
}
