"""FastAPI 应用入口"""
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.auth import get_current_user
from app.database import init_db
from app.mail import enabled, send_notification
from app.websocket import manager
from app.routers import menus, orders, auth, users, uploads


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """启动时初始化数据库"""
    init_db()
    yield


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


@app.get("/")
def root():
    """健康检查"""
    return {"message": "家庭点餐系统运行中", "docs": "/docs"}


@app.get("/health")
def health():
    """健康检查端点"""
    return {"status": "ok"}


@app.post("/api/mail/test")
async def test_mail(current_user=Depends(get_current_user)):
    """管理员测试邮件配置是否可用"""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="仅管理员可测试")
    if not enabled():
        return {"ok": False, "message": "邮件通知未启用（MAIL_ENABLED 未开启）"}
    try:
        await send_notification("测试邮件", "如果你收到这封邮件，说明邮件通知配置成功。")
        return {"ok": True, "message": "测试邮件已发送"}
    except Exception as e:
        return {"ok": False, "message": f"发送失败：{e}"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 端点：客户端连接后实时接收订单推送"""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        manager.disconnect(websocket)


# 提供前端静态文件（如果存在）
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
