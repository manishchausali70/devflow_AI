from fastapi import APIRouter, Depends

from .agents import AGENT_DESCRIPTIONS, GeminiProvider, get_provider, run_agent
from .auth import get_current_user
from .models import User
from .schemas import AgentDefinitionRead, AgentRunRequest, AgentRunResponse, AgentType

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentDefinitionRead])
def list_agents(user: User = Depends(get_current_user)) -> list[AgentDefinitionRead]:
    del user
    return [
        AgentDefinitionRead(id=agent_type, name=name, description=description)
        for agent_type, (name, description) in AGENT_DESCRIPTIONS.items()
    ]


@router.post("/{agent_type}/run", response_model=AgentRunResponse)
async def execute_agent(
    agent_type: AgentType,
    payload: AgentRunRequest,
    user: User = Depends(get_current_user),
    provider: GeminiProvider = Depends(get_provider),
) -> AgentRunResponse:
    del user
    output = await run_agent(provider, agent_type, payload.task, payload.context)
    return AgentRunResponse(agent_type=agent_type, output=output, model=provider.model)
