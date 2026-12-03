"""用户管理 API（管理员专用）"""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.auth import get_current_admin, get_current_user
from app.database import get_db
from app.models import User
from app.routers.sync import bump

router = APIRouter(prefix="/api/users", tags=["users"])


class UserResponse(BaseModel):
    id: int
    username: str
    is_admin: bool
    created_at: datetime


class UserUpdate(BaseModel):
    is_admin: Optional[bool] = None


def _to_response(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "is_admin": bool(user.is_admin),
        "created_at": user.created_at,
    }


@router.get("/simple")
def list_users_simple(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """家庭成员精简列表（所有登录用户可见），用于下单时指定用餐人"""
    return [
        {"id": user.id, "username": user.username}
        for user in db.query(User).order_by(User.id).all()
    ]


@router.get("/", response_model=List[UserResponse])
def list_users(
    db: Session = Depends(get_db), current_admin: User = Depends(get_current_admin)
):
    """获取所有用户列表"""
    return [_to_response(user) for user in db.query(User).order_by(User.id).all()]


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    update: UserUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """更新用户权限"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    if user_id == current_admin.id and update.is_admin is False:
        raise HTTPException(status_code=400, detail="不能取消自己的管理员权限")

    if user.is_admin and update.is_admin is False:
        admin_count = db.query(User).filter(User.is_admin.is_(True)).count()
        if admin_count <= 1:
            raise HTTPException(status_code=400, detail="至少保留一名管理员")

    if update.is_admin is not None:
        user.is_admin = update.is_admin

    bump(db, "users")
    db.commit()
    db.refresh(user)
    return _to_response(user)


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """删除用户"""
    if user_id == current_admin.id:
        raise HTTPException(status_code=400, detail="不能删除自己")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    if user.is_admin:
        admin_count = db.query(User).filter(User.is_admin.is_(True)).count()
        if admin_count <= 1:
            raise HTTPException(status_code=400, detail="至少保留一名管理员")

    db.delete(user)
    bump(db, "users")
    db.commit()
    return {"message": "已删除"}
