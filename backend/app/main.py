from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .agent_routes import router as agents_router
from .auth import router as auth_router
from .config import get_settings
from .email_auth import router as email_auth_router
from .execution_routes import router as executions_router
from .knowledge import router as knowledge_router
from .login_otp import router as login_otp_router
from .orchestration import router as orchestration_router
from .projects import router as projects_router
from .workflows import router as workflows_router

settings = get_settings()
app = FastAPI(title="DevFlow AI API", version="0.1.0")
allowed_origins = [settings.frontend_origin]
if settings.app_env.lower() == "development":
    allowed_origins.extend(
        [
            "http://127.0.0.1:3000",
            "http://127.0.0.1:3101",
        ]
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
for router in (
    auth_router,
    email_auth_router,
    login_otp_router,
    projects_router,
    workflows_router,
    agents_router,
    orchestration_router,
    executions_router,
    knowledge_router,
):
    app.include_router(router, prefix="/api/v1")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
