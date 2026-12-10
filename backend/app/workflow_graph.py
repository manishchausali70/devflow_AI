from collections import defaultdict, deque

from fastapi import HTTPException

from .schemas import WorkflowCreate


def validate_workflow_graph(workflow: WorkflowCreate) -> None:
    node_ids = [node.id for node in workflow.nodes]
    if len(node_ids) != len(set(node_ids)):
        raise HTTPException(status_code=422, detail="Workflow node IDs must be unique")

    known_ids = set(node_ids)
    edges = set()
    outgoing: dict[str, list[str]] = defaultdict(list)
    indegree = {node_id: 0 for node_id in known_ids}

    for edge in workflow.edges:
        if edge.id in edges:
            raise HTTPException(status_code=422, detail="Workflow edge IDs must be unique")
        edges.add(edge.id)
        if edge.source not in known_ids or edge.target not in known_ids:
            raise HTTPException(
                status_code=422,
                detail="Every workflow edge must connect nodes in this workflow",
            )
        if edge.source == edge.target:
            raise HTTPException(status_code=422, detail="Workflow nodes cannot connect to themselves")
        outgoing[edge.source].append(edge.target)
        indegree[edge.target] += 1

    ready = deque(node_id for node_id, degree in indegree.items() if degree == 0)
    visited = 0
    while ready:
        node_id = ready.popleft()
        visited += 1
        for target in outgoing[node_id]:
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if visited != len(known_ids):
        raise HTTPException(status_code=422, detail="Workflow connections cannot contain a cycle")


def topological_node_ids(node_ids: list[str], edges: list[tuple[str, str]]) -> list[str]:
    outgoing: dict[str, list[str]] = defaultdict(list)
    indegree = {node_id: 0 for node_id in node_ids}
    for source, target in edges:
        outgoing[source].append(target)
        indegree[target] += 1

    ready = deque(node_id for node_id in node_ids if indegree[node_id] == 0)
    ordered: list[str] = []
    while ready:
        node_id = ready.popleft()
        ordered.append(node_id)
        for target in outgoing[node_id]:
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if len(ordered) != len(node_ids):
        raise ValueError("Workflow connections cannot contain a cycle")
    return ordered
