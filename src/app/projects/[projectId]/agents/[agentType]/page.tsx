"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import AppShell from "@/components/workspace/app-shell";
import { AGENT_OPTIONS } from "@/lib/agents";
import { api } from "@/lib/api";
import type { AgentResponse, Project } from "@/lib/types";

const codingLanguages = [
  "C",
  "C++",
  "C#",
  "Java",
  "Python",
  "JavaScript",
  "TypeScript",
  "Go",
  "Rust",
  "PHP",
  "Ruby",
  "Swift",
  "Kotlin",
  "Other",
];

const codingScopes = {
  "full-project": "Full project (frontend and backend)",
  frontend: "Frontend only",
  backend: "Backend only",
} as const;

type CodingOutputPart =
  | { type: "text"; content: string }
  | { type: "code"; language: string; content: string };

function splitCodingOutput(output: string): CodingOutputPart[] {
  const parts: CodingOutputPart[] = [];
  const codeFence = /^(`{3,})([^\r\n]*)\r?\n([\s\S]*?)^\1[ \t]*\r?$/gm;
  let cursor = 0;
  let match: RegExpExecArray | null;

  while ((match = codeFence.exec(output)) !== null) {
    if (match.index > cursor) {
      parts.push({ type: "text", content: output.slice(cursor, match.index) });
    }
    parts.push({ type: "code", language: match[2].trim(), content: match[3] });
    cursor = codeFence.lastIndex;
  }

  if (cursor < output.length) {
    parts.push({ type: "text", content: output.slice(cursor) });
  }
  return parts;
}

function CodingOutput({ output }: { output: string }) {
  const parts = splitCodingOutput(output);
  if (!parts.some((part) => part.type === "code")) {
    return <pre className="generated-code"><code>{output}</code></pre>;
  }

  return (
    <div className="coding-output">
      {parts.map((part, partIndex) => {
        if (part.type === "code") {
          return (
            <div className="generated-code-block" key={partIndex}>
              {part.language && <span className="generated-code-language">{part.language}</span>}
              <pre className="generated-code"><code>{part.content}</code></pre>
            </div>
          );
        }

        return part.content.split("\n").map((line, lineIndex) => {
          const heading = /^(#{1,3})\s+(.+)$/.exec(line);
          const key = `${partIndex}-${lineIndex}`;
          if (heading) return <h3 className="coding-output-heading" key={key}>{heading[2]}</h3>;
          if (!line.trim()) return <div className="coding-output-spacer" key={key} />;
          return <p className="coding-output-line" key={key}>{line}</p>;
        });
      })}
    </div>
  );
}

export default function ProjectAgentPage() {
  const { projectId, agentType } = useParams<{ projectId: string; agentType: string }>();
  const agent = AGENT_OPTIONS.find((option) => option.id === agentType);
  const [project, setProject] = useState<Project | null>(null);
  const [task, setTask] = useState("");
  const [context, setContext] = useState("");
  const [codingLanguage, setCodingLanguage] = useState("Python");
  const [customLanguage, setCustomLanguage] = useState("");
  const [codingScope, setCodingScope] = useState<keyof typeof codingScopes>("full-project");
  const [output, setOutput] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!agent) return;
    let active = true;
    api.get<Project>(`/projects/${projectId}`)
      .then((projectData) => {
        if (active) setProject(projectData);
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError instanceof Error ? requestError.message : "Could not load this project.");
        }
      });
    return () => {
      active = false;
    };
  }, [agent, projectId]);

  async function runAgent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!agent || !project) return;
    setBusy(true);
    setError("");
    setOutput("");
    try {
      const projectContext = [
        `Project: ${project.name}`,
        `Description: ${project.description || "(none provided)"}`,
        `Additional context:\n${context || "(none provided)"}`,
        ...(agent.id === "coding"
          ? [
              `Preferred programming language: ${codingLanguage === "Other" ? customLanguage.trim() : codingLanguage}`,
              `Requested scope: ${codingScopes[codingScope]}. Generate this part first.`,
              "Use the preferred language as the primary language. If a requested layer needs another language, explain why and identify it.",
            ]
          : []),
      ].join("\n\n");
      const result = await api.post<AgentResponse>(`/agents/${agent.id}/run`, {
        task,
        context: projectContext,
      });
      setOutput(result.output);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : `${agent.name} agent failed.`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="page-heading">
        <div>
          <Link href={`/projects/${projectId}`} className="back-link">← Project</Link>
          <p className="eyebrow">PROJECT SPECIALIST</p>
          <h1>{agent?.name ?? "Agent"}{project ? ` · ${project.name}` : ""}</h1>
          <p className="muted">{agent?.description ?? "This specialist section is not available."}</p>
        </div>
      </div>
      {error && <p className="notice notice-error" role="alert">{error}</p>}
      {!agent ? (
        <section className="panel"><p className="muted">Choose a supported project specialist.</p></section>
      ) : (
        <section className="panel">
          <div className="panel-heading">
            <div><p className="eyebrow">{agent.name.toUpperCase()}</p><h2>Work on a project task</h2></div>
          </div>
          <form className="form-stack" onSubmit={(event) => void runAgent(event)}>
            {agent.id === "coding" && (
              <>
                <label>
                  What do you want to generate first?
                  <select
                    value={codingScope}
                    onChange={(event) => {
                      const scope = event.currentTarget.value;
                      if (scope === "full-project" || scope === "frontend" || scope === "backend") {
                        setCodingScope(scope);
                      }
                    }}
                  >
                    {Object.entries(codingScopes).map(([scope, label]) => (
                      <option key={scope} value={scope}>{label}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Programming language
                  <select value={codingLanguage} onChange={(event) => setCodingLanguage(event.target.value)}>
                    {codingLanguages.map((language) => <option key={language}>{language}</option>)}
                  </select>
                </label>
                {codingLanguage === "Other" && (
                  <label>
                    Enter a language
                    <input
                      required
                      maxLength={80}
                      value={customLanguage}
                      onChange={(event) => setCustomLanguage(event.target.value)}
                      placeholder="e.g. Dart"
                    />
                  </label>
                )}
              </>
            )}
            <label>
              Task
              <textarea
                required
                maxLength={10000}
                rows={5}
                value={task}
                onChange={(event) => setTask(event.target.value)}
                placeholder={
                  agent.id === "coding"
                    ? "Describe the complete project or feature you want generated."
                    : `What should the ${agent.name.toLowerCase()} specialist do?`
                }
              />
            </label>
            {agent.id === "coding" && (
              <p className="field-hint">The coding agent will return a project file tree, complete file contents, and setup instructions.</p>
            )}
            <label>
              Additional context <span className="optional-label">Optional</span>
              <textarea
                maxLength={24000}
                rows={4}
                value={context}
                onChange={(event) => setContext(event.target.value)}
                placeholder="Add relevant details. The project name and description are included automatically."
              />
            </label>
            <button
              className="button button-primary"
              disabled={
                busy ||
                !project ||
                (agent.id === "coding" && codingLanguage === "Other" && !customLanguage.trim())
              }
            >
              {busy
                ? "Generating…"
                : agent.id === "coding"
                  ? "Generate project code"
                  : `Run ${agent.name.toLowerCase()} agent`}
            </button>
          </form>
        </section>
      )}
      {output && (
        <section className="panel output-panel">
          <p className="eyebrow">{agent?.id === "coding" ? "GENERATED PROJECT CODE" : "AGENT OUTPUT"}</p>
          {agent?.id === "coding" ? <CodingOutput output={output} /> : <pre>{output}</pre>}
        </section>
      )}
    </AppShell>
  );
}
