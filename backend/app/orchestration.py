import asyncio

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from .agents import GeminiProvider, get_provider, run_agent
from .auth import get_current_user
from .models import User
from .schemas import (
    OrchestrationPlan,
    OrchestrationRequest,
    OrchestrationResponse,
    OrchestrationStepResult,
)

router = APIRouter(tags=["orchestration"])


def _parse_plan(text: str) -> OrchestrationPlan:
    normalized = text.strip()
    if normalized.startswith("```"):
        normalized = normalized.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        plan = OrchestrationPlan.model_validate_json(normalized)
    except ValidationError as error:
        raise HTTPException(status_code=502, detail="The AI provider returned an invalid task plan.") from error
    seen_ids: set[str] = set()
    for task in plan.tasks:
        if task.id in seen_ids or len(task.depends_on) != len(set(task.depends_on)):
            raise HTTPException(
                status_code=502, detail="The AI provider returned an invalid task plan."
            )
        if any(dependency not in seen_ids for dependency in task.depends_on):
            raise HTTPException(
                status_code=502, detail="The AI provider returned an invalid task plan."
            )
        seen_ids.add(task.id)
    return plan


async def _create_plan(
    payload: OrchestrationRequest, provider: GeminiProvider
) -> OrchestrationPlan:
    plan_text = await provider.generate(
        "Create a compact execution plan for this task. Return only JSON with a top-level "
        '"tasks" array. Each task must have id, agent_type, task, and depends_on. Use 1-6 '
        "tasks, unique short IDs, one of these agent_type values: research, coding, planning, "
        "analysis, documentation, testing. Dependencies must refer to earlier tasks only.\n\n"
        f"Task:\n{payload.task}\n\nContext:\n{payload.context or '(none provided)'}"
    )
    return _parse_plan(plan_text)


@router.post("/orchestrator/plan", response_model=OrchestrationPlan)
@router.post("/orchestration/plan", response_model=OrchestrationPlan, include_in_schema=False)
async def plan_orchestration(
    payload: OrchestrationRequest,
    user: User = Depends(get_current_user),
    provider: GeminiProvider = Depends(get_provider),
) -> OrchestrationPlan:
    del user
    return await _create_plan(payload, provider)


@router.post("/orchestrator/run", response_model=OrchestrationResponse)
@router.post("/orchestration/run", response_model=OrchestrationResponse, include_in_schema=False)
async def orchestrate(
    payload: OrchestrationRequest,
    user: User = Depends(get_current_user),
    provider: GeminiProvider = Depends(get_provider),
) -> OrchestrationResponse:
    del user
    plan = await _create_plan(payload, provider)
    remaining = list(plan.tasks)
    outputs: dict[str, str] = {}
    failed: dict[str, str] = {}
    blocked: set[str] = set()
    results: dict[str, OrchestrationStepResult] = {}

    while remaining:
        ready = [
            item
            for item in remaining
            if all(dependency in outputs or dependency in failed or dependency in blocked
                   for dependency in item.depends_on)
        ]
        if not ready:
            raise HTTPException(status_code=502, detail="The AI provider returned an invalid task plan.")

        runnable = []
        for item in ready:
            unavailable = [
                dependency
                for dependency in item.depends_on
                if dependency in failed or dependency in blocked
            ]
            if unavailable:
                results[item.id] = OrchestrationStepResult(
                    task_id=item.id,
                    agent_type=item.agent_type,
                    status="blocked",
                    error=f"Required task did not complete: {', '.join(unavailable)}",
                )
                blocked.add(item.id)
            else:
                task_context = "\n\n".join(
                    [payload.context, *(f"Previous task {key}:\n{outputs[key]}" for key in item.depends_on)]
                )
                runnable.append((item, task_context))

        async def run_one(task_id: str, agent_type: str, task: str, task_context: str):
            try:
                return await run_agent(provider, agent_type, task, task_context), None
            except HTTPException as error:
                return None, str(error.detail)

        agent_results = await asyncio.gather(
            *(
                run_one(item.id, item.agent_type, item.task, task_context)
                for item, task_context in runnable
            )
        )
        for (item, _), (output, error) in zip(runnable, agent_results):
            if error is not None:
                failed[item.id] = error
                results[item.id] = OrchestrationStepResult(
                    task_id=item.id,
                    agent_type=item.agent_type,
                    status="failed",
                    error=error,
                )
            else:
                outputs[item.id] = output or ""
                results[item.id] = OrchestrationStepResult(
                    task_id=item.id,
                    agent_type=item.agent_type,
                    status="completed",
                    output=output,
                )
        ready_ids = {item.id for item in ready}
        remaining = [item for item in remaining if item.id not in ready_ids]

    steps = [results[item.id] for item in plan.tasks]
    status_value = "completed" if all(step.status == "completed" for step in steps) else "failed"
    return OrchestrationResponse(status=status_value, plan=plan, steps=steps)
