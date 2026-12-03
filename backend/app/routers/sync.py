"""资源版本号：写操作递增，客户端比对后决定是否需要重新拉取"""
from typing import Dict

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import User

router = APIRouter(prefix="/api/sync", tags=["sync"])

RESOURCES = ("menus", "orders", "history", "users", "settings")


def bump(db: Session, *keys: str) -> None:
    """在写操作的同一事务内递增版本；调用方随后 db.commit() 一起提交。
    用 SQL 的 version+1 避免读改写竞态。
    """
    for key in keys:
        db.execute(
            text("UPDATE sync_state SET version = version + 1 WHERE key = :k"),
            {"k": key},
        )


@router.get("/state", response_model=Dict[str, int])
def get_sync_state(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """各资源当前版本号 + 服务端时间。登录用户可读。"""
    rows = db.execute(text("SELECT key, version FROM sync_state")).fetchall()
    state = {row[0]: int(row[1]) for row in rows}
    for key in RESOURCES:
        state.setdefault(key, 0)
    return state
