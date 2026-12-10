# Project proposal

## Summary

DevFlow AI provides a single workspace for turning project goals into repeatable, observable AI-assisted workflows. Users organize work into projects, create workflows visually, assign specialist agents, and use private project documents as context.

## Problem and approach

AI work is often fragmented across tools and difficult to reproduce or monitor. DevFlow brings planning, workflow configuration, execution history, outputs, and project knowledge together. A graph-based editor makes the sequence explicit, while execution records make progress and failures inspectable.

## Intended users

Small product, engineering, research, and operations teams that want to compose AI tasks without building a custom orchestration interface. The current implementation is a single-user-per-account MVP; shared team membership and collaboration are not implemented.

## Scope and outcomes

The MVP includes accounts, projects, visual workflow editing, six specialist agent types, dependency-aware orchestration, run history, document retrieval, and basic usage analytics. Success is measured by a user being able to create a project, build and run a workflow, inspect its outputs, and ask questions grounded in uploaded project files.

## Constraints

Gemini-backed generation requires a user-configured API key. The current background execution mechanism is in-process and non-durable. Production use therefore requires appropriate queueing, persistent storage, monitoring, and operational controls; see [Deployment](deployment.md).
