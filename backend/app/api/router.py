"""聚合各领域模块的API路由。"""

from fastapi import APIRouter, Depends

from app.core.rate_limit import enforce_api_rate_limit
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import admin_router
from app.modules.auth.router import router as auth_router
from app.modules.briefs.router import admin_router as briefs_admin_router
from app.modules.briefs.router import router as briefs_router
from app.modules.chat.router import chat_router
from app.modules.documents.router import documents_router
from app.modules.engagement.router import router as engagement_router
from app.modules.home.router import router as home_router
from app.modules.models.router import admin_router as models_admin_router
from app.modules.models.router import chat_models_router
from app.modules.reports.router import router as reports_router
from app.modules.timeline.router import router as timeline_router

api_router = APIRouter(dependencies=[Depends(enforce_api_rate_limit)])
api_router.include_router(auth_router)
api_router.include_router(admin_router)
api_router.include_router(audit_router)
api_router.include_router(home_router)
api_router.include_router(models_admin_router)
api_router.include_router(chat_models_router)
api_router.include_router(timeline_router)
api_router.include_router(briefs_router)
api_router.include_router(briefs_admin_router)
api_router.include_router(reports_router)
api_router.include_router(documents_router)
api_router.include_router(chat_router)
api_router.include_router(engagement_router)
