"""用户认证 API"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.auth import (
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models import User

router = APIRouter(prefix="/api/auth", tags=["auth"])


class UserCreate(BaseModel):
    username: str
    password: str
    is_admin: bool = False


class UserOut(BaseModel):
    id: int
    username: str
    is_admin: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str


@router.post("/register", response_model=UserOut)
def register(user: UserCreate, db: Session = Depends(get_db)):
    """用户注册：首位注册者自动成为管理员，其余一律普通用户。

    后续管理员资格只能由首位管理员在用户管理中赋予。
    """
    username = user.username.strip()
    password = user.password.strip()
    if not username or not password:
        raise HTTPException(status_code=400, detail="用户名和密码不能为空")
    if len(password) < 4:
        raise HTTPException(status_code=400, detail="密码至少 4 位")

    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")

    admin_exists = db.query(User).filter(User.is_admin.is_(True)).first() is not None

    db_user = User(
        username=username,
        password=hash_password(password),
        is_admin=not admin_exists,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    remember: bool = Query(False, description="记住登录，使用更长有效期"),
    db: Session = Depends(get_db),
):
    """用户登录；remember=true 时签发长期 token"""
    user = db.query(User).filter(User.username == form_data.username.strip()).first()
    if not user or not verify_password(form_data.password, user.password):
        raise HTTPException(
            status_code=401,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(
        access_token=create_access_token(user, remember=remember), token_type="bearer"
    )


_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


@router.post("/refresh", response_model=Token)
def refresh(token: str = Depends(_oauth2_scheme), db: Session = Depends(get_db)):
    """用未过期的 token 换取新 token，实现静默续期"""
    try:
        payload = decode_access_token(token)
    except ValueError:
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    user = db.query(User).filter(User.id == payload["id"]).first()
    if not user:
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    return Token(
        access_token=create_access_token(user, remember=bool(payload.get("remember"))),
        token_type="bearer",
    )


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    """获取当前用户信息"""
    return {
        "id": current_user.id,
        "username": current_user.username,
        "is_admin": bool(current_user.is_admin),
    }
