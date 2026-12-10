import json
from datetime import datetime
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be blank")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be blank")
        return cleaned


class UserRead(BaseModel):
    id: str
    email: EmailStr
    name: str

    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    user: UserRead


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=5000)
    color: str = Field(default="violet", max_length=20)

    @field_validator("name")
    @classmethod
    def validate_project_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Project name cannot be blank")
        return cleaned

    @field_validator("color")
    @classmethod
    def validate_project_color(cls, value: str) -> str:
        if value not in {"violet", "blue", "cyan", "emerald", "amber"}:
            raise ValueError("Choose a supported project color")
        return value


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=5000)
    color: Optional[str] = Field(default=None, max_length=20)

    @field_validator("name")
    @classmethod
    def validate_project_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Project name cannot be blank")
        return cleaned

    @field_validator("color")
    @classmethod
    def validate_project_color(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value not in {"violet", "blue", "cyan", "emerald", "amber"}:
            raise ValueError("Choose a supported project color")
        return value


class ProjectRead(BaseModel):
    id: str
    name: str
    description: str
    color: str
    created_at: datetime
    updated_at: datetime
    workflow_count: int = 0
    execution_count: int = 0
    document_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class ActivityRead(BaseModel):
    id: str
    action: str
    summary: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NodePosition(BaseModel):
    x: float
    y: float


class WorkflowNodeInput(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=36)
    kind: Literal["trigger", "agent", "output", "note"]
    label: str = Field(min_length=1, max_length=160)
    position: NodePosition
    config: dict[str, Any] = Field(default_factory=dict)

    @field_validator("label")
    @classmethod
    def validate_label(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Node label cannot be blank")
        return cleaned

    @field_validator("config")
    @classmethod
    def validate_config_size(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(json.dumps(value, ensure_ascii=True)) > 10000:
            raise ValueError("Node configuration cannot exceed 10,000 characters")
        return value


class WorkflowEdgeInput(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=36)
    source: str = Field(min_length=1, max_length=36)
    target: str = Field(min_length=1, max_length=36)
    source_handle: Optional[str] = Field(default=None, max_length=80)
    target_handle: Optional[str] = Field(default=None, max_length=80)


class WorkflowCreate(BaseModel):
    name: str = Field(default="Untitled workflow", min_length=1, max_length=160)
    description: str = Field(default="", max_length=5000)
    nodes: list[WorkflowNodeInput] = Field(default_factory=list, max_length=100)
    edges: list[WorkflowEdgeInput] = Field(default_factory=list, max_length=300)

    @field_validator("name")
    @classmethod
    def validate_workflow_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Workflow name cannot be blank")
        return cleaned


class WorkflowUpdate(WorkflowCreate):
    pass


class WorkflowNodeRead(BaseModel):
    id: str
    kind: str
    label: str
    position: dict[str, float]
    config: dict[str, Any]


class WorkflowEdgeRead(BaseModel):
    id: str
    source: str
    target: str
    source_handle: Optional[str]
    target_handle: Optional[str]


class WorkflowRead(BaseModel):
    id: str
    project_id: str
    name: str
    description: str
    nodes: list[WorkflowNodeRead]
    edges: list[WorkflowEdgeRead]


class AgentRunRequest(BaseModel):
    task: str = Field(min_length=1, max_length=10000)
    context: str = Field(default="", max_length=30000)

    @field_validator("task")
    @classmethod
    def validate_task(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Task cannot be blank")
        return cleaned


class AgentDefinitionRead(BaseModel):
    id: str
    name: str
    description: str


class AgentRunResponse(BaseModel):
    agent_type: str
    output: str
    model: str


AgentType = Literal["research", "coding", "planning", "analysis", "documentation", "testing"]


class OrchestrationRequest(BaseModel):
    task: str = Field(min_length=1, max_length=10000)
    context: str = Field(default="", max_length=30000)

    @field_validator("task")
    @classmethod
    def validate_orchestration_task(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Task cannot be blank")
        return cleaned


class OrchestrationTaskPlan(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    agent_type: AgentType
    task: str = Field(min_length=1, max_length=5000)
    depends_on: list[str] = Field(default_factory=list, max_length=6)


class OrchestrationPlan(BaseModel):
    tasks: list[OrchestrationTaskPlan] = Field(min_length=1, max_length=6)


class OrchestrationStepResult(BaseModel):
    task_id: str
    agent_type: AgentType
    status: Literal["completed", "failed", "blocked"]
    output: Optional[str] = None
    error: Optional[str] = None


class OrchestrationResponse(BaseModel):
    status: Literal["completed", "failed"]
    plan: OrchestrationPlan
    steps: list[OrchestrationStepResult]


class ExecutionRequest(BaseModel):
    input: str = Field(default="", max_length=10000)


class ExecutionStepRead(BaseModel):
    id: str
    node_id: Optional[str]
    node_label: str
    agent_type: str
    status: str
    input: dict[str, Any]
    result: Optional[dict[str, Any]]
    error: Optional[str]
    attempts: int
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    log: str

    model_config = ConfigDict(from_attributes=True)


class ExecutionRead(BaseModel):
    id: str
    project_id: str
    workflow_id: str
    status: str
    input: dict[str, Any]
    result: Optional[dict[str, Any]]
    error: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    steps: list[ExecutionStepRead]

    model_config = ConfigDict(from_attributes=True)


class DocumentRead(BaseModel):
    id: str
    filename: str
    content_type: str
    status: str
    created_at: datetime
    character_count: int


class DocumentContentRead(DocumentRead):
    content: str


class KnowledgeSearchResult(BaseModel):
    document_id: str
    filename: str
    excerpt: str
    score: int


class KnowledgeAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be blank")
        return cleaned


class KnowledgeAnswer(BaseModel):
    answer: str
    sources: list[KnowledgeSearchResult]
    model: str


class AnalyticsRead(BaseModel):
    project_count: int
    workflow_count: int
    document_count: int
    total_runs: int
    completed_runs: int
    failed_runs: int
    queued_runs: int
    running_runs: int
    success_rate: Optional[float]
    average_duration_seconds: Optional[float]
