from fastapi import APIRouter
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.workspaces import router as workspaces_router
from app.api.v1.endpoints.submissions import router as submissions_router
from app.api.v1.endpoints.analysis import router as analysis_router
from app.api.v1.endpoints.chat import router as chat_router
from app.api.v1.endpoints.execution import router as execution_router
from app.api.v1.endpoints.ai import router as ai_router
from app.api.v1.endpoints.testing import router as testing_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(health_router)
api_router.include_router(workspaces_router)
api_router.include_router(submissions_router)
api_router.include_router(analysis_router)
api_router.include_router(chat_router)
api_router.include_router(execution_router)
api_router.include_router(ai_router)
api_router.include_router(testing_router)
