"""认证工具：密码哈希、签名 Token 与权限依赖"""
import base64
import hashlib
import hmac
import json
import os
import time

import bcrypt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# 部署时建议通过环境变量覆盖，避免 token 被伪造
SECRET_KEY = os.environ.get("SECRET_KEY", "family-ordering-dev-secret-change-me")
TOKEN_TTL_SECONDS = int(os.environ.get("TOKEN_TTL_SECONDS", str(30 * 24 * 60 * 60)))
REMEMBER_TTL_SECONDS = int(os.environ.get("REMEMBER_TTL_SECONDS", str(365 * 24 * 60 * 60)))


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_password(password: str) -> str:
    """bcrypt 密码哈希（bcrypt 最多处理 72 字节）"""
    raw = password.encode("utf-8")[:72]
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("ascii")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        raw = plain_password.encode("utf-8")[:72]
        return bcrypt.checkpw(raw, hashed_password.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return False


def create_access_token(user: User, remember: bool = False) -> str:
    """生成带 HMAC 签名和有效期的 token，格式：payload.signature

    remember=True 时使用更长的有效期，用于「记住登录」免密场景。
    """
    ttl = REMEMBER_TTL_SECONDS if remember else TOKEN_TTL_SECONDS
    payload = {
        "id": user.id,
        "username": user.username,
        "is_admin": bool(user.is_admin),
        "remember": bool(remember),
        "exp": int(time.time()) + ttl,
    }
    body = _b64encode(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    signature = _b64encode(
        hmac.new(SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    )
    return f"{body}.{signature}"


def decode_access_token(token: str) -> dict:
    """校验 token 签名与有效期，失败时抛 ValueError"""
    try:
        body, signature = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("invalid token format") from exc

    expected = _b64encode(
        hmac.new(SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(signature, expected):
        raise ValueError("invalid token signature")

    try:
        payload = json.loads(_b64decode(body))
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError("invalid token payload") from exc

    if not isinstance(payload.get("id"), int) or payload.get("exp", 0) < time.time():
        raise ValueError("token expired or malformed")
    return payload


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    """从 token 解析当前登录用户"""
    auth_error = HTTPException(
        status_code=401,
        detail="登录已过期，请重新登录",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
    except (ValueError, UnicodeDecodeError):
        raise auth_error

    user = db.query(User).filter(User.id == payload["id"]).first()
    if not user:
        raise auth_error
    return user


def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    """要求当前用户是管理员"""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return current_user
