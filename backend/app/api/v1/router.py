from fastapi import APIRouter

from app.api.v1.endpoints import (
    analytics,
    auth,
    employees,
    notifications,
    projects,
    search,
    workflows,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(employees.router)
api_router.include_router(notifications.router)
api_router.include_router(search.router)
api_router.include_router(projects.router)
api_router.include_router(workflows.router)
api_router.include_router(analytics.router)
