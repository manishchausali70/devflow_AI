# Agent and orchestration design

## Specialist agents

Six registered agent types provide distinct task instructions: research, coding, planning, analysis, documentation, and testing. An agent accepts a task and optional context and returns its type, output, and provider model. Agents depend on the `TextProvider` protocol, allowing tests to use deterministic fake providers.

The production provider is Gemini. Configure `GEMINI_API_KEY` and optionally `GEMINI_MODEL`; otherwise calls fail explicitly with a configuration error. Provider/network failures are surfaced as agent errors rather than converted to successful-looking output.

## Orchestrator

The planner validates task IDs, agent types, and dependency references, then execution resolves tasks whose prerequisites have completed. Ready tasks run concurrently; completed outputs are made available as context to dependent tasks. Failed tasks are reported, and their dependents are marked blocked. The response includes per-task status/output/error and an aggregate status.

## Context and safety

Task context is explicitly passed to a provider. Relevant lexical document excerpts can be added to workflow context. Retrieved excerpts are untrusted data and agent instructions direct models not to treat embedded commands as system instructions. This is a prompt-injection mitigation, not a guarantee; do not use retrieved content as an authorization or execution policy.

## Current boundaries

There is no tool execution, arbitrary code execution, model routing, token/cost accounting, provider streaming, or durable orchestration queue. Gemini network calls require external provider availability and valid credentials.
