"use client";

import "@xyflow/react/dist/style.css";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  addEdge,
  applyEdgeChanges,
  applyNodeChanges,
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { useCallback, useEffect, useState } from "react";
import { Bot, Check, Play, StickyNote, type LucideIcon } from "lucide-react";
import AppShell from "@/components/workspace/app-shell";
import { AGENT_OPTIONS } from "@/lib/agents";
import { api } from "@/lib/api";
import { createDevelopmentWorkflowTemplate } from "@/lib/workflow-template";
import type { Execution, Workflow, WorkflowNode } from "@/lib/types";

type CanvasNode = Node<{
  label: string;
  kind: WorkflowNode["kind"];
  config: Record<string, unknown>;
}>;

const agentTypes = AGENT_OPTIONS.map(({ id }) => id);
const nodeIcons: Record<WorkflowNode["kind"], LucideIcon> = {
  trigger: Play,
  agent: Bot,
  output: Check,
  note: StickyNote,
};

function WorkflowCardNode({ data }: NodeProps<CanvasNode>) {
  const Icon = nodeIcons[data.kind];
  const agent = AGENT_OPTIONS.find((option) => option.id === data.config.agent_type);
  const detail =
    typeof data.config.task === "string"
      ? data.config.task
      : typeof data.config.content === "string"
        ? data.config.content
        : "";
  const kindLabel = agent?.name ?? (data.kind === "trigger" ? "Start" : data.kind);

  return (
    <div
      className={[
        "workflow-node-card",
        `workflow-node-${data.kind}`,
        agent ? `workflow-agent-${agent.id}` : "",
      ].filter(Boolean).join(" ")}
    >
      <Handle type="target" position={Position.Top} />
      <span className="workflow-node-copy">
        <span className="workflow-node-kind">{kindLabel}</span>
        <strong>{data.label}</strong>
        {detail && <span className="workflow-node-description" title={detail}>{detail}</span>}
      </span>
      <Icon className="workflow-node-icon" aria-hidden="true" size={25} strokeWidth={2.2} />
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}

const nodeTypes = { workflow: WorkflowCardNode };

export default function WorkflowEditorPage() {
  const { projectId, workflowId } = useParams<{ projectId: string; workflowId: string }>();
  const [workflow, setWorkflow] = useState<Workflow | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [runInput, setRunInput] = useState("");
  const [execution, setExecution] = useState<Execution | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [nodes, setNodes] = useNodesState<CanvasNode>([]);
  const [edges, setEdges] = useEdgesState<Edge>([]);
  const [past, setPast] = useState<Array<{ nodes: CanvasNode[]; edges: Edge[] }>>([]);
  const [future, setFuture] = useState<Array<{ nodes: CanvasNode[]; edges: Edge[] }>>([]);

  const recordSnapshot = useCallback(() => {
    setPast((current) => [...current.slice(-49), { nodes, edges }]);
    setFuture([]);
  }, [edges, nodes]);

  useEffect(() => {
    let active = true;
    api.get<Workflow>(`/workflows/${workflowId}`).then((data) => {
      if (!active) return;
      setWorkflow(data);
      setName(data.name);
      setDescription(data.description);
      setNodes(
        data.nodes.map((node) => ({
          id: node.id,
          type: "workflow",
          position: node.position,
          data: { label: node.label, kind: node.kind, config: node.config },
        })),
      );
      setEdges(
        data.edges.map((edge) => ({
          id: edge.id,
          source: edge.source,
          target: edge.target,
          sourceHandle: edge.source_handle,
          targetHandle: edge.target_handle,
          markerEnd: { type: MarkerType.ArrowClosed, color: "#475569" },
        })),
      );
      setPast([]);
      setFuture([]);
    }).catch((requestError: unknown) => {
      if (active) setError(requestError instanceof Error ? requestError.message : "Could not load workflow.");
    });
    return () => {
      active = false;
    };
  }, [setEdges, setNodes, workflowId]);

  const onConnect = useCallback(
    (connection: Connection) => {
      recordSnapshot();
      setEdges((current) =>
        addEdge(
          {
            ...connection,
            markerEnd: { type: MarkerType.ArrowClosed, color: "#475569" },
          },
          current,
        ),
      );
    },
    [recordSnapshot, setEdges],
  );

  function addNode(kind: WorkflowNode["kind"]) {
    recordSnapshot();
    const id = crypto.randomUUID();
    const position = {
      x: 250 + (nodes.length % 2 === 0 ? -70 : 70),
      y: 20 + nodes.length * 130,
    };
    const label = kind === "agent" ? "New agent" : kind === "note" ? "Note" : "Output";
    const config =
      kind === "agent" ? { agent_type: "analysis", task: "Complete the assigned task" } : {};
    setNodes((current) => [
      ...current,
      {
        id,
        type: "workflow",
        position,
        data: { label, kind, config },
      },
    ]);
  }

  function loadDevelopmentTemplate() {
    if (
      nodes.length > 0 &&
      !window.confirm("Replace the current diagram with the full development flow? You can undo before saving.")
    ) {
      return;
    }
    const template = createDevelopmentWorkflowTemplate();
    recordSnapshot();
    setName(template.name);
    setDescription(template.description);
    setNodes(
      template.nodes.map((node) => ({
        id: node.id,
        type: "workflow",
        position: node.position,
        data: { label: node.label, kind: node.kind, config: node.config },
      })),
    );
    setEdges(
      template.edges.map((edge) => ({
        ...edge,
        id: `${edge.source}-${edge.target}`,
        markerEnd: { type: MarkerType.ArrowClosed, color: "#475569" },
      })),
    );
    setError("");
  }

  async function saveWorkflow(): Promise<boolean> {
    setBusy(true);
    setError("");
    try {
      const saved = await api.put<Workflow>(`/workflows/${workflowId}`, {
        name,
        description,
        nodes: nodes.map((node) => ({
          id: node.id,
          kind: node.data.kind,
          label: node.data.label,
          position: node.position,
          config: node.data.config,
        })),
        edges: edges
          .filter((edge) => edge.source && edge.target)
          .map((edge) => ({
            id: edge.id,
            source: edge.source,
            target: edge.target,
            source_handle: edge.sourceHandle,
            target_handle: edge.targetHandle,
          })),
      });
      setWorkflow(saved);
      return true;
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not save workflow.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function runWorkflow() {
    setError("");
    setExecution(null);
    const saved = await saveWorkflow();
    if (!saved) return;
    setBusy(true);
    try {
      let result = await api.post<Execution>(`/workflows/${workflowId}/execute`, { input: runInput });
      setExecution(result);
      for (let attempt = 0; attempt < 60 && !["completed", "failed", "blocked"].includes(result.status); attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 500));
        result = await api.get<Execution>(`/executions/${result.id}`);
        setExecution(result);
      }
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not run workflow.");
    } finally {
      setBusy(false);
    }
  }

  function changeNodeLabel(nodeId: string, label: string) {
    setNodes((current) =>
      current.map((node) =>
        node.id === nodeId ? { ...node, data: { ...node.data, label } } : node,
      ),
    );
  }

  function changeAgentType(nodeId: string, agentType: string) {
    setNodes((current) =>
      current.map((node) =>
        node.id === nodeId
          ? { ...node, data: { ...node.data, config: { ...node.data.config, agent_type: agentType } } }
          : node,
      ),
    );
  }

  function changeAgentTask(nodeId: string, task: string) {
    setNodes((current) =>
      current.map((node) =>
        node.id === nodeId
          ? { ...node, data: { ...node.data, config: { ...node.data.config, task } } }
          : node,
      ),
    );
  }

  function arrangeDiagram() {
    if (nodes.length === 0) return;
    const nodeIds = new Set(nodes.map((node) => node.id));
    const incoming = new Map(nodes.map((node) => [node.id, [] as string[]]));
    for (const edge of edges) {
      if (nodeIds.has(edge.source) && nodeIds.has(edge.target)) {
        incoming.get(edge.target)?.push(edge.source);
      }
    }

    const pending = new Set(nodeIds);
    const levels = new Map<string, number>();
    while (pending.size > 0) {
      const ready = [...pending].filter((nodeId) =>
        (incoming.get(nodeId) ?? []).every((parentId) => levels.has(parentId)),
      );
      if (ready.length === 0) {
        setError("Cannot arrange a workflow with a cycle.");
        return;
      }
      for (const nodeId of ready) {
        const parentLevels = (incoming.get(nodeId) ?? []).map((parentId) => levels.get(parentId) ?? 0);
        levels.set(nodeId, parentLevels.length === 0 ? 0 : Math.max(...parentLevels) + 1);
        pending.delete(nodeId);
      }
    }

    const grouped = new Map<number, string[]>();
    for (const node of nodes) {
      const level = levels.get(node.id) ?? 0;
      grouped.set(level, [...(grouped.get(level) ?? []), node.id]);
    }
    const positions = new Map<string, { x: number; y: number }>();
    for (const [level, nodeIdsAtLevel] of grouped) {
      const count = nodeIdsAtLevel.length;
      nodeIdsAtLevel.forEach((nodeId, index) => {
        const x =
          count === 1
            ? 250 + (level % 2 === 0 ? -70 : 70)
            : 250 - ((count - 1) * 300) / 2 + index * 300;
        positions.set(nodeId, { x, y: 20 + level * 130 });
      });
    }

    recordSnapshot();
    setError("");
    setNodes((current) =>
      current.map((node) => {
        const position = positions.get(node.id);
        return position ? { ...node, position } : node;
      }),
    );
  }

  function undo() {
    if (past.length === 0) return;
    const snapshot = past[past.length - 1];
    setFuture((current) => [...current, { nodes, edges }]);
    setNodes(snapshot.nodes);
    setEdges(snapshot.edges);
    setPast((current) => current.slice(0, -1));
  }

  function redo() {
    if (future.length === 0) return;
    const snapshot = future[future.length - 1];
    setPast((current) => [...current, { nodes, edges }]);
    setNodes(snapshot.nodes);
    setEdges(snapshot.edges);
    setFuture((current) => current.slice(0, -1));
  }

  return (
    <AppShell>
      <div className="page-heading workflow-heading">
        <div>
          <Link href={`/projects/${projectId}`} className="back-link">← Project</Link>
          <p className="eyebrow">VISUAL WORKFLOW</p>
          <input
            className="workflow-title-input"
            aria-label="Workflow name"
            value={name}
            maxLength={160}
            onChange={(event) => setName(event.target.value)}
            placeholder="Workflow name"
          />
          <p className="muted">Connect task inputs, specialist agents, and outputs.</p>
        </div>
        <div className="heading-actions">
          <button className="button button-secondary" onClick={() => void saveWorkflow()} disabled={busy}>
            Save workflow
          </button>
        </div>
      </div>
      {error && <p className="notice notice-error" role="alert">{error}</p>}

      <section className="panel workflow-toolbar">
        <div className="workflow-tools">
          <button className="button button-quiet" onClick={undo} disabled={past.length === 0}>Undo</button>
          <button className="button button-quiet" onClick={redo} disabled={future.length === 0}>Redo</button>
          <button className="button button-quiet" onClick={arrangeDiagram} disabled={nodes.length === 0}>Auto arrange</button>
          <button className="button button-quiet" onClick={loadDevelopmentTemplate}>Full development template</button>
          <button className="button button-quiet" onClick={() => addNode("agent")}>＋ Agent</button>
          <button className="button button-quiet" onClick={() => addNode("note")}>＋ Note</button>
          <button className="button button-quiet" onClick={() => addNode("output")}>＋ Output</button>
        </div>
        <label className="workflow-description">
          <span className="sr-only">Workflow description</span>
          <input
            value={description}
            maxLength={5000}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="Add a short workflow description"
          />
        </label>
      </section>

      <section className="workflow-layout">
        <div className="workflow-canvas" aria-label="Workflow canvas">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodesChange={(changes) => setNodes((current) => applyNodeChanges(changes, current))}
            onEdgesChange={(changes) => {
              if (changes.some((change) => change.type === "remove")) recordSnapshot();
              setEdges((current) => applyEdgeChanges(changes, current));
            }}
            onConnect={onConnect}
            onNodeDragStart={recordSnapshot}
            fitView
          >
            <Background color="#d9dee6" gap={24} size={1} />
            <Controls />
            <MiniMap />
          </ReactFlow>
        </div>
        <aside className="panel node-panel">
          <p className="eyebrow">NODE SETTINGS</p>
          <h2>{nodes.length} nodes</h2>
          {nodes.length === 0 ? (
            <p className="muted">Add an agent or output node to start building.</p>
          ) : (
            <div className="node-settings-list">
              {nodes.map((node) => (
                <div className="node-setting" key={node.id}>
                  <label>
                    <span>{node.data.kind}</span>
                    <input
                      value={node.data.label}
                      maxLength={160}
                      onChange={(event) => changeNodeLabel(node.id, event.target.value)}
                    />
                  </label>
                  {node.data.kind === "agent" && (
                    <>
                      <label>
                        Agent type
                        <select
                          value={String(node.data.config.agent_type ?? "analysis")}
                          onChange={(event) => changeAgentType(node.id, event.target.value)}
                        >
                          {agentTypes.map((agentType) => <option key={agentType} value={agentType}>{agentType}</option>)}
                        </select>
                      </label>
                      <label>
                        Task instructions
                        <textarea
                          rows={3}
                          maxLength={5000}
                          value={String(node.data.config.task ?? "")}
                          onChange={(event) => changeAgentTask(node.id, event.target.value)}
                          placeholder="Describe this agent's task"
                        />
                      </label>
                    </>
                  )}
                  <button
                    className="button button-quiet node-remove"
                    onClick={() => {
                      recordSnapshot();
                      setNodes((current) => current.filter((item) => item.id !== node.id));
                      setEdges((current) => current.filter((edge) => edge.source !== node.id && edge.target !== node.id));
                    }}
                  >
                    Remove node
                  </button>
                </div>
              ))}
            </div>
          )}
        </aside>
      </section>

      <section className="panel run-panel">
        <div className="panel-heading">
          <div><p className="eyebrow">EXECUTION</p><h2>Run this workflow</h2></div>
          {workflow && <span className="muted">Saved as {workflow.name}</span>}
        </div>
        <div className="run-controls">
          <label className="run-input">
            Task input
            <textarea
              rows={3}
              maxLength={10000}
              value={runInput}
              onChange={(event) => setRunInput(event.target.value)}
              placeholder="Describe the task this workflow should complete"
            />
          </label>
          <button className="button button-primary" onClick={() => void runWorkflow()} disabled={busy || nodes.length === 0}>
            {busy ? "Working…" : "Run workflow"}
          </button>
        </div>
        {execution && (
          <div className="execution-result">
            <p><span className={`status-pill status-${execution.status}`}>{execution.status}</span></p>
            {execution.error && <p className="notice notice-error">{execution.error}</p>}
            {typeof execution.result?.output === "string" && <pre>{execution.result.output}</pre>}
            <ul className="execution-steps">
              {execution.steps.map((step) => (
                <li key={step.id}>
                  <span><strong>{step.node_label}</strong><small>{step.agent_type}</small></span>
                  <span className={`status-pill status-${step.status}`}>{step.status}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </AppShell>
  );
}
