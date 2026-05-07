from fastapi import APIRouter

from app.api.routes.admin import router as admin_router
from app.api.routes.health import router as health_router
from app.api.routes.models import router as models_router
from app.api.routes.proxy import router as proxy_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(models_router, prefix="/v1", tags=["models"])
api_router.include_router(proxy_router, prefix="/v1", tags=["proxy"])
