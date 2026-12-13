"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import AppShell from "@/components/workspace/app-shell";
import { AGENT_OPTIONS } from "@/lib/agents";
import { api } from "@/lib/api";
import { createDevelopmentWorkflowTemplate } from "@/lib/workflow-template";
import type {
  Activity,
  Analytics,
  DocumentItem,
  KnowledgeSearchResult,
  Project,
  Workflow,
} from "@/lib/types";

export default function ProjectPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const router = useRouter();
  const fileInput = useRef<HTMLInputElement>(null);
  const [project, setProject] = useState<Project | null>(null);
  const [projectAnalytics, setProjectAnalytics] = useState<Analytics | null>(null);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [activities, setActivities] = useState<Activity[]>([]);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [query, setQuery] = useState("");
  const [question, setQuestion] = useState("");
  const [searchResults, setSearchResults] = useState<KnowledgeSearchResult[]>([]);
  const [summaries, setSummaries] = useState<Record<string, string>>({});
  const [answer, setAnswer] = useState("");
  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [projectData, analyticsData, workflowData, activityData, documentData] = await Promise.all([
        api.get<Project>(`/projects/${projectId}`),
        api.get<Analytics>(`/projects/${projectId}/analytics`),
        api.get<Workflow[]>(`/projects/${projectId}/workflows`),
        api.get<Activity[]>(`/projects/${projectId}/activities`),
        api.get<DocumentItem[]>(`/projects/${projectId}/documents`),
      ]);
      setProject(projectData);
      setProjectAnalytics(analyticsData);
      setEditName(projectData.name);
      setEditDescription(projectData.description);
      setWorkflows(workflowData);
      setActivities(activityData);
      setDocuments(documentData);
      setError("");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not load this project.");
    }
  }, [projectId]);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<Project>(`/projects/${projectId}`),
      api.get<Analytics>(`/projects/${projectId}/analytics`),
      api.get<Workflow[]>(`/projects/${projectId}/workflows`),
      api.get<Activity[]>(`/projects/${projectId}/activities`),
      api.get<DocumentItem[]>(`/projects/${projectId}/documents`),
    ])
      .then(([projectData, analyticsData, workflowData, activityData, documentData]) => {
        if (!active) return;
        setProject(projectData);
        setProjectAnalytics(analyticsData);
        setEditName(projectData.name);
        setEditDescription(projectData.description);
        setWorkflows(workflowData);
        setActivities(activityData);
        setDocuments(documentData);
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError instanceof Error ? requestError.message : "Could not load this project.");
        }
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  async function createWorkflow() {
    setBusy(true);
    setError("");
    try {
      const workflow = await api.post<Workflow>(`/projects/${projectId}/workflows`, {
        ...createDevelopmentWorkflowTemplate(),
      });
      router.push(`/projects/${projectId}/workflows/${workflow.id}`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not create workflow.");
    } finally {
      setBusy(false);
    }
  }

  async function uploadDocument(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = fileInput.current?.files?.[0];
    if (!file) return;
    setBusy(true);
    setError("");
    const formData = new FormData();
    formData.set("file", file);
    try {
      await api.post<DocumentItem>(`/projects/${projectId}/documents`, formData);
      if (fileInput.current) fileInput.current.value = "";
      await load();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not upload document.");
    } finally {
      setBusy(false);
    }
  }

  async function searchKnowledge(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    try {
      const results = await api.get<KnowledgeSearchResult[]>(
        `/projects/${projectId}/knowledge/search?q=${encodeURIComponent(query)}`,
      );
      setSearchResults(results);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Search failed.");
    }
  }

  async function askKnowledge(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setAnswer("");
    try {
      const result = await api.post<{ answer: string }>(
        `/projects/${projectId}/knowledge/ask`,
        { question },
      );
      setAnswer(result.answer);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not answer question.");
    }
  }

  async function deleteDocument(documentId: string) {
    setError("");
    try {
      await api.delete<void>(`/projects/${projectId}/documents/${documentId}`);
      await load();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not delete document.");
    }
  }

  async function summarizeDocument(documentId: string) {
    setError("");
    try {
      const result = await api.post<{ summary: string }>(
        `/projects/${projectId}/documents/${documentId}/summary`,
      );
      setSummaries((current) => ({ ...current, [documentId]: result.summary }));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not summarize document.");
    }
  }

  async function saveProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const updated = await api.patch<Project>(`/projects/${projectId}`, {
        name: editName,
        description: editDescription,
      });
      setProject(updated);
      setEditing(false);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not update project.");
    } finally {
      setBusy(false);
    }
  }

  async function deleteProject() {
    if (!window.confirm("Delete this project and its workflows and documents?")) return;
    setBusy(true);
    setError("");
    try {
      await api.delete<void>(`/projects/${projectId}`);
      router.replace("/dashboard");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not delete project.");
      setBusy(false);
    }
  }

  return (
    <AppShell>
      {project ? (
        <>
          <div className="page-heading">
            <div>
              <Link href="/dashboard" className="back-link">← All projects</Link>
              <p className="eyebrow">PROJECT WORKSPACE</p>
              <h1>{project.name}</h1>
              <p className="muted">{project.description || "Keep workflows and project knowledge together."}</p>
            </div>
            <div className="heading-actions">
              <button className="button button-quiet" onClick={() => setEditing((current) => !current)}>Edit project</button>
              <button className="button button-quiet" onClick={() => void deleteProject()} disabled={busy}>Delete</button>
              <button className="button button-primary" onClick={() => void createWorkflow()} disabled={busy}>
                {busy ? "Working…" : "Create workflow"}
              </button>
            </div>
          </div>
          {error && <p className="notice notice-error" role="alert">{error}</p>}
          {editing && (
            <section className="panel recent-panel">
              <div className="panel-heading"><div><p className="eyebrow">PROJECT DETAILS</p><h2>Edit project</h2></div></div>
              <form className="form-stack" onSubmit={(event) => void saveProject(event)}>
                <label>Name<input required maxLength={160} value={editName} onChange={(event) => setEditName(event.target.value)} /></label>
                <label>Description<textarea rows={3} maxLength={5000} value={editDescription} onChange={(event) => setEditDescription(event.target.value)} /></label>
                <div className="heading-actions">
                  <button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Save project"}</button>
                  <button type="button" className="button button-secondary" onClick={() => setEditing(false)}>Cancel</button>
                </div>
              </form>
            </section>
          )}
          <section className="metric-grid" aria-label="Project overview">
            {[
              ["Workflows", project.workflow_count],
              ["Runs", projectAnalytics?.total_runs ?? "—"],
              ["Success rate", projectAnalytics?.success_rate == null ? "—" : `${projectAnalytics.success_rate.toFixed(1)}%`],
              ["Documents", project.document_count],
            ].map(([label, value]) => <article className="metric-card" key={label}><span className="muted">{label}</span><strong>{value}</strong></article>)}
          </section>

          <div className="content-grid">
            <section className="panel">
              <div className="panel-heading">
                <div><p className="eyebrow">SPECIALIST WORKSPACE</p><h2>Choose an agent</h2></div>
                <span className="panel-count">{AGENT_OPTIONS.length}</span>
              </div>
              <div className="agent-grid">
                {AGENT_OPTIONS.map((agent) => (
                  <Link
                    className="panel agent-card"
                    href={`/projects/${projectId}/agents/${agent.id}`}
                    key={agent.id}
                  >
                    <span className="agent-icon">{agent.name.slice(0, 1)}</span>
                    <h2>{agent.name}</h2>
                    <p className="muted">{agent.description}</p>
                  </Link>
                ))}
              </div>
            </section>
            <section className="panel">
              <div className="panel-heading">
                <div><p className="eyebrow">VISUAL BUILDER</p><h2>Workflow diagram</h2></div>
                <span className="panel-count">{workflows.length}</span>
              </div>
              <p className="muted">Connect task inputs, specialist agents, and outputs in a visual workflow.</p>
              {workflows[0] ? (
                <Link
                  className="button button-secondary"
                  href={`/projects/${projectId}/workflows/${workflows[0].id}`}
                >
                  Open diagram
                </Link>
              ) : (
                <button className="button button-primary" onClick={() => void createWorkflow()} disabled={busy}>
                  {busy ? "Working…" : "Create diagram"}
                </button>
              )}
            </section>
          </div>

          <div className="content-grid">
            <section className="panel">
              <div className="panel-heading">
                <div><p className="eyebrow">BUILDER</p><h2>Workflows</h2></div>
                <span className="panel-count">{workflows.length}</span>
              </div>
              {workflows.length === 0 ? (
                <div className="empty-state"><h3>Make your first workflow</h3><p className="muted">Connect a task input, agents, and an output.</p></div>
              ) : (
                <div className="project-list">
                  {workflows.map((workflow) => (
                    <Link
                      className="project-row"
                      href={`/projects/${projectId}/workflows/${workflow.id}`}
                      key={workflow.id}
                    >
                      <span className="workflow-mark">↗</span>
                      <span className="project-row-copy">
                        <strong>{workflow.name}</strong>
                        <span className="muted">{workflow.nodes.length} nodes · {workflow.description || "No description"}</span>
                      </span>
                      <span className="text-link">Open</span>
                    </Link>
                  ))}
                </div>
              )}
            </section>

            <section className="panel">
              <div className="panel-heading">
                <div><p className="eyebrow">KNOWLEDGE</p><h2>Project documents</h2></div>
                <span className="panel-count">{documents.length}</span>
              </div>
              <form className="upload-row" onSubmit={(event) => void uploadDocument(event)}>
                <input ref={fileInput} type="file" accept=".pdf,.txt,.md,.markdown" aria-label="Choose a PDF, text, or Markdown file" required />
                <button className="button button-secondary" disabled={busy}>Upload</button>
              </form>
              {documents.length === 0 ? (
                <p className="muted">Add a PDF, TXT, or Markdown file to search project knowledge.</p>
              ) : (
                <ul className="document-list">
                  {documents.map((document) => (
                    <li className="document-item" key={document.id}>
                      <span><strong>{document.filename}</strong><small>{document.character_count.toLocaleString()} characters</small></span>
                      <span className="document-actions">
                        <button className="button button-quiet" onClick={() => void summarizeDocument(document.id)}>Summarize</button>
                        <button className="button button-quiet" onClick={() => void deleteDocument(document.id)}>Remove</button>
                      </span>
                      {summaries[document.id] && <p className="document-summary">{summaries[document.id]}</p>}
                    </li>
                  ))}
                </ul>
              )}
              <form className="form-stack knowledge-form" onSubmit={(event) => void searchKnowledge(event)}>
                <label>Search documents<input required value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search project knowledge" /></label>
                <button className="button button-secondary">Search</button>
              </form>
              {searchResults.length > 0 && (
                <ul className="search-results">
                  {searchResults.map((result) => <li key={result.document_id}><strong>{result.filename}</strong><p>{result.excerpt}</p></li>)}
                </ul>
              )}
              <form className="form-stack knowledge-form" onSubmit={(event) => void askKnowledge(event)}>
                <label>Ask your documents<input required value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="What should I know?" /></label>
                <button className="button button-primary">Ask AI</button>
              </form>
              {answer && <p className="answer-block">{answer}</p>}
            </section>
          </div>

          <section className="panel recent-panel">
            <div className="panel-heading"><div><p className="eyebrow">PROJECT HISTORY</p><h2>Recent activity</h2></div></div>
            {activities.length === 0 ? <p className="muted">Project activity will appear here.</p> : (
              <ul className="activity-list">
                {activities.map((activity) => (
                  <li key={activity.id}><span className="activity-dot" /><span><strong>{activity.summary}</strong><small>{new Date(activity.created_at).toLocaleString()}</small></span></li>
                ))}
              </ul>
            )}
          </section>
        </>
      ) : (
        <div className="workspace-card"><p className="muted">Loading project…</p></div>
      )}
    </AppShell>
  );
}
