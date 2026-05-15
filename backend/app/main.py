import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.security import decode_token
from app.db.session import AsyncSessionLocal, engine
from app.models import Base, User
from app.websocket.manager import manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.websocket("/ws/projects/{project_id}")
async def websocket_project_events(
    websocket: WebSocket,
    project_id: uuid.UUID,
    token: str = Query(""),
):
    sub = decode_token(token)
    if not sub:
        await websocket.close(code=4401)
        return
    try:
        uid = uuid.UUID(sub)
    except ValueError:
        await websocket.close(code=4401)
        return

    async with AsyncSessionLocal() as db:
        user = await db.get(User, uid)
        if not user:
            await websocket.close(code=4401)
            return
        from app.api.v1.endpoints.projects import _get_project_allowed

        p = await _get_project_allowed(db, user, project_id)
        if not p:
            await websocket.close(code=4403)
            return

    await websocket.accept()
    manager.subscribe_project(project_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(project_id, websocket)
