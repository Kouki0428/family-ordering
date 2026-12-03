"""菜单管理 API"""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.auth import get_current_user
from app.database import get_db
from app.models import Menu, User
from app.routers.sync import bump

router = APIRouter(prefix="/api/menus", tags=["menus"])


class MenuCreate(BaseModel):
    name: str
    category: str = "其他"
    meal_type: str = "早餐"  # 早餐/午餐/晚餐/夜宵
    description: str = ""
    image_url: str = ""
    is_available: bool = True


class MenuUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    meal_type: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    is_available: Optional[bool] = None


class MenuOut(BaseModel):
    id: int
    name: str
    category: str
    meal_type: str
    description: str = ""
    image_url: str = ""
    is_available: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


@router.get("/", response_model=List[MenuOut])
def list_menus(
    meal_type: Optional[str] = None,
    include_unavailable: bool = False,
    db: Session = Depends(get_db),
):
    """获取菜单；默认只返回可售菜品，管理员后台可查看下架菜品"""
    query = db.query(Menu)
    if not include_unavailable:
        query = query.filter(Menu.is_available == 1)
    if meal_type:
        query = query.filter(Menu.meal_type == meal_type)
    return query.order_by(Menu.id).all()


@router.get("/{menu_id}", response_model=MenuOut)
def get_menu(menu_id: int, db: Session = Depends(get_db)):
    """获取单个菜单详情"""
    menu = db.query(Menu).filter(Menu.id == menu_id).first()
    if not menu:
        raise HTTPException(status_code=404, detail="菜单不存在")
    return menu


@router.post("/", response_model=MenuOut)
def create_menu(
    menu: MenuCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """创建新菜单（所有登录用户均可）"""
    name = menu.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="菜品名称不能为空")

    db_menu = Menu(
        name=name,
        category=menu.category or "其他",
        meal_type=menu.meal_type or "早餐",
        description=menu.description or "",
        image_url=menu.image_url or "",
        is_available=1 if menu.is_available else 0,
    )
    db.add(db_menu)
    bump(db, "menus")
    db.commit()
    db.refresh(db_menu)
    return db_menu


@router.put("/{menu_id}", response_model=MenuOut)
def update_menu(
    menu_id: int,
    menu: MenuUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """更新菜单（所有登录用户均可）"""
    db_menu = db.query(Menu).filter(Menu.id == menu_id).first()
    if not db_menu:
        raise HTTPException(status_code=404, detail="菜单不存在")

    for field, value in menu.model_dump(exclude_unset=True).items():
        if field == "name" and value is not None:
            value = value.strip()
            if not value:
                raise HTTPException(status_code=400, detail="菜品名称不能为空")
        if field == "is_available" and value is not None:
            value = 1 if value else 0
        setattr(db_menu, field, value)

    bump(db, "menus")
    db.commit()
    db.refresh(db_menu)
    return db_menu


@router.delete("/{menu_id}")
def delete_menu(
    menu_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """删除菜单（所有登录用户均可）"""
    db_menu = db.query(Menu).filter(Menu.id == menu_id).first()
    if not db_menu:
        raise HTTPException(status_code=404, detail="菜单不存在")
    db.delete(db_menu)
    bump(db, "menus")
    db.commit()
    return {"message": "已删除"}
