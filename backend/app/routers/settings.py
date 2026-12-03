"""设置：发件邮箱配置（管理员）、个人通知偏好（家庭成员）"""
import smtplib
import ssl
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.mail import get_config, save_config
from app.models import User
from app.routers.sync import bump

router = APIRouter(prefix="/api/settings", tags=["settings"])


class MailConfigIn(BaseModel):
    enabled: bool = False
    host: str = ""
    port: int = 465
    user: str = ""
    password: str = ""
    tls: bool = False


class NotifyIn(BaseModel):
    # 系统通知（铃铛 / APK 推送）
    notify_system: bool = True
    notify_system_types: List[str] = []
    # 邮箱通知
    notify_email: str = ""
    notify_types: List[str] = []


def _require_admin(current_user):
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="仅管理员可操作")


@router.get("/mail")
def get_mail_config(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """管理员读取发件配置。
    授权码绝不下发（连打码都不给），只返回 password_set 标记——
    否则前端把打码串当真值回传，会把 16 位授权码覆盖成 8 位假值。
    """
    _require_admin(current_user)
    cfg = get_config(db)
    return {**cfg, "password": "", "password_set": bool(cfg.get("password"))}


@router.put("/mail")
def update_mail_config(data: MailConfigIn, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """管理员保存发件配置。授权码传空串表示沿用原值。"""
    _require_admin(current_user)
    cfg = get_config(db)
    payload = data.model_dump()
    if not payload["password"]:
        payload["password"] = cfg.get("password", "")
    payload["fallback_to"] = cfg.get("fallback_to", [])
    # save_config 内部会 commit，bump 放在它之前，随同一事务提交
    bump(db, "settings")
    saved = save_config(db, payload)
    return {**saved, "password": "", "password_set": True}


@router.post("/mail/test")
async def test_mail(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """管理员发送一封测试邮件到自己的收件邮箱（或发件邮箱）"""
    _require_admin(current_user)
    cfg = get_config(db)
    if not (cfg.get("host") and cfg.get("user") and cfg.get("password")):
        raise HTTPException(status_code=400, detail="请先填写 SMTP 配置")
    recipient = current_user.notify_email or cfg["user"]
    try:
        import asyncio
        from app.mail import _send_sync
        await asyncio.to_thread(
            _send_sync, cfg, [recipient],
            "测试邮件", "如果你收到这封邮件，说明发件邮箱配置成功。", "",
        )
        return {"ok": True, "message": f"测试邮件已发送到 {recipient}"}
    except Exception as e:
        return {"ok": False, "message": f"发送失败：{e}"}


@router.get("/notify")
def get_notify(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """读取自己的通知偏好"""
    return {
        "notify_system": current_user.notify_system if current_user.notify_system is not None else True,
        "notify_system_types": current_user.notify_system_types or [],
        "notify_email": current_user.notify_email or "",
        "notify_types": current_user.notify_types or [],
    }


@router.put("/notify")
def update_notify(data: NotifyIn, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """保存自己的通知偏好"""
    user = db.query(User).filter(User.id == current_user.id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.notify_system = data.notify_system
    user.notify_system_types = data.notify_system_types
    user.notify_email = data.notify_email.strip()
    user.notify_types = data.notify_types
    db.commit()
    return {
        "notify_system": user.notify_system,
        "notify_system_types": user.notify_system_types,
        "notify_email": user.notify_email,
        "notify_types": user.notify_types,
    }
