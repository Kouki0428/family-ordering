"""图片上传 API：保存到本地持久化目录，返回可直接访问的 URL"""
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.auth import get_current_user
from app.database import DB_PATH
from app.models import User

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

# 与数据库同目录的 uploads 目录；Docker 中 DB_PATH=/data/ordering.db -> /data/uploads（已持久化）
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", str(Path(DB_PATH).parent / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
}
MEDIA_TYPES = {v: k for k, v in ALLOWED.items()}


@router.post("/", summary="上传菜品图片")
async def upload_image(
    file: UploadFile = File(...),
    _user: User = Depends(get_current_user),
):
    """上传图片到本地目录，返回相对 URL（走 nginx /api 代理访问）"""
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    ext = ALLOWED.get(content_type)
    if not ext:
        raise HTTPException(
            status_code=400,
            detail="仅支持 JPG / PNG / GIF / WebP / BMP 图片",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="文件内容为空")
    if len(data) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="图片大小不能超过 5 MB")

    filename = uuid.uuid4().hex + ext
    target = UPLOAD_DIR / filename
    await run_in_threadpool(target.write_bytes, data)

    return {"url": f"/api/uploads/{filename}", "filename": filename, "size": len(data)}


@router.get("/{filename}", summary="读取已上传图片")
async def get_image(filename: str):
    """按文件名返回图片。文件名由服务端生成，不含路径分隔符。"""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="非法文件名")

    path = UPLOAD_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="图片不存在")

    return FileResponse(path, media_type=MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream"))
