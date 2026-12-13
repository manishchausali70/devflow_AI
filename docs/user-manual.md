# User manual

## Account and workspace

Open the web application and register with a name, email, and password, or sign in to an existing account. The workspace provides Overview, Projects, Agents, Runs, Activity, and Settings sections. Sign out from the workspace navigation.

## Projects

Create a project with a name, optional description, and color. The new project opens with separate Research, Coding, Planning, Analysis, Documentation, and Testing specialist sections. Each section runs its specialist with the project name and description as context. In Coding, choose a programming language and whether to generate frontend, backend, or a full project. Coding responses are instructed to include a file tree, complete file contents, and setup instructions. Open a project later to return to its specialist sections, workflows, and knowledge documents. Rename or update it from the project controls; deleting a project removes its associated workspace data.

## Build and run a workflow

Choose Workflow diagram in a project to open the visual editor, or create a new diagram if the project does not have one yet. A new diagram starts with a full-stack development flow from requirements and architecture through frontend, backend, integration testing, and documentation. Each step includes an explanation in its card and full task instructions in node settings. The canvas uses colored step cards on a white background with arrows showing flow direction. Use Auto arrange to lay out connected steps top-to-bottom. Add agent nodes, configure each task, and connect nodes to express prerequisites. Save the graph before running. The editor validates the graph and shows validation errors; after submitting a valid graph, monitor the queued run and inspect each step's status, attempts, output, and errors.

Independent steps can execute concurrently. A dependent step runs only after its predecessors succeed. A missing `GEMINI_API_KEY` or provider error is reported as a failed agent step.

## Agents and orchestration

Use the project specialist sections for tasks tied to a project, or the Agents view for standalone tasks. The available types are research, coding, planning, analysis, documentation, and testing. Set `GEMINI_API_KEY` on the backend to run AI tasks. Orchestrated tasks can declare dependencies; the planner validates those dependencies and the runner reports failures and blocked tasks.

## Project knowledge

Upload PDF, TXT, or Markdown documents in a project workspace. Uploads are private to the owning account. The current limits are 5 MB per file, 100 pages per PDF, 200,000 extracted characters, and 100 documents per project. Search extracted text, open or download an owned file, ask a question against matching excerpts, or request a document summary. Retrieval is lexical and responses depend on the configured Gemini provider.

## Runs and analytics

The Runs view shows recent workflow execution status and step details. The Overview and project analytics summarize counts, run outcomes, success rate, and average duration. Metrics are based on persisted runs, so interrupted in-process jobs may remain incomplete until operational recovery is added.
