"""FastAPI 应用入口"""
import asyncio
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.websocket import manager
from app.routers import menus, orders, auth, users, uploads, settings, sync


async def _auto_sweep_loop():
    """后台定时扫描超时菜品：每 60 秒一次，不阻塞主循环"""
    from app.routers.orders import sweep_expired_items
    while True:
        try:
            await asyncio.to_thread(sweep_expired_items)
        except Exception as e:
            print(f"[sweep-loop] {e}", flush=True)
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """启动时初始化数据库 + 启动超时扫描后台任务"""
    init_db()
    task = asyncio.create_task(_auto_sweep_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="家庭点餐系统 API",
    description="基于 FastAPI + SQLite + WebSocket 的家庭点餐服务",
    version="1.1.0",
    lifespan=lifespan,
)

# CORS 配置（内网使用；通配符时不能同时允许凭证）
origins = [origin.strip() for origin in os.environ.get("CORS_ORIGINS", "*").split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials="*" not in origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(menus.router)
app.include_router(orders.router)
app.include_router(uploads.router)
app.include_router(settings.router)
app.include_router(sync.router)


@app.get("/")
def root():
    """健康检查"""
    return {"message": "家庭点餐系统运行中", "docs": "/docs"}


@app.get("/health")
def health():
    """健康检查端点"""
    return {"status": "ok"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 端点：客户端连接后实时接收订单推送 + 在线状态"""
    from app.auth import decode_access_token

    user_id = None
    token = websocket.query_params.get("token")
    if token:
        try:
            user_id = decode_access_token(token).get("id")
        except Exception:
            user_id = None

    await manager.connect(websocket, user_id)
    await manager.broadcast_online()
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        await manager.broadcast_online()
    except Exception:
        manager.disconnect(websocket)
        await manager.broadcast_online()


# 提供前端静态文件（如果存在）
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
