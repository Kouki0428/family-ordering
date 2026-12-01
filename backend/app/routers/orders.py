"""订单管理 API"""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.auth import get_current_user
from app.database import get_db
from app.models import Menu, Order, User
from app.websocket import manager

router = APIRouter(prefix="/api/orders", tags=["orders"])

MEAL_TYPES = ("早餐", "午餐", "晚餐", "夜宵")
VALID_STATUSES = ("待确认", "预订", "已完成")
ACTIVE_STATUSES = ("待确认", "预订")


class OrderItem(BaseModel):
    menu_id: int
    name: str
    quantity: int = 1


class OrderCreate(BaseModel):
    items: List[OrderItem]
    note: str = ""
    meal_type: str = "早餐"


class OrderStatusUpdate(BaseModel):
    status: str


class OrderOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    status: str
    meal_type: str = "早餐"
    items: List[dict]
    note: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


def _serialize_order(order: Order, username: Optional[str] = None) -> dict:
    return {
        "id": order.id,
        "user_id": order.user_id,
        "username": username,
        "status": order.status,
        "meal_type": order.meal_type or "早餐",
        "items": order.items or [],
        "note": order.note or "",
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }


def _username_of(db: Session, order: Order) -> Optional[str]:
    if not order.user_id:
        return None
    user = db.query(User).filter(User.id == order.user_id).first()
    return user.username if user else None


async def broadcast_order_created(order: Order, username: Optional[str] = None):
    """广播新订单创建消息"""
    await manager.broadcast(
        {
            "type": "order_created",
            "data": {"order": _broadcast_order(order, username)},
        }
    )


async def broadcast_order_status_changed(order: Order, username: Optional[str] = None):
    """广播订单状态变更消息"""
    await manager.broadcast(
        {
            "type": "order_status_changed",
            "data": {"order": _broadcast_order(order, username)},
        }
    )


def _broadcast_order(order: Order, username: Optional[str] = None) -> dict:
    return {
        "id": order.id,
        "status": order.status,
        "meal_type": order.meal_type or "早餐",
        "items": order.items or [],
        "note": order.note or "",
        "username": username,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }


@router.get("/active", response_model=List[OrderOut])
def list_active_orders(db: Session = Depends(get_db)):
    """后厨大屏用：只返回未完成的订单，无需登录（内网只读）"""
    orders = (
        db.query(Order)
        .filter(Order.status.in_(ACTIVE_STATUSES))
        .order_by(Order.created_at.asc())
        .all()
    )
    return [_serialize_order(order, _username_of(db, order)) for order in orders]


@router.get("/all", response_model=List[OrderOut])
def list_all_orders(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """获取所有订单（登录用户可见）"""
    orders = db.query(Order).order_by(Order.created_at.desc()).all()
    return [_serialize_order(order, _username_of(db, order)) for order in orders]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取订单详情"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return _serialize_order(order, _username_of(db, order))


@router.post("/", response_model=OrderOut)
async def create_order(
    order: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """创建新订单"""
    if not order.items:
        raise HTTPException(status_code=400, detail="购物车为空")
    if order.meal_type not in MEAL_TYPES:
        raise HTTPException(status_code=400, detail=f"无效餐段，可选：{MEAL_TYPES}")

    items_data = []
    for item in order.items:
        if item.quantity < 1:
            raise HTTPException(status_code=400, detail="菜品数量至少为 1")
        menu = db.query(Menu).filter(Menu.id == item.menu_id).first()
        if not menu:
            raise HTTPException(status_code=400, detail=f"菜品 {item.menu_id} 不存在")
        items_data.append(
            {
                "menu_id": item.menu_id,
                "name": item.name.strip() or menu.name,
                "quantity": item.quantity,
            }
        )

    db_order = Order(
        user_id=current_user.id,
        status="待确认",
        meal_type=order.meal_type,
        items=items_data,
        note=order.note or "",
    )
    db.add(db_order)
    db.commit()
    db.refresh(db_order)

    await broadcast_order_created(db_order, current_user.username)
    return _serialize_order(db_order, current_user.username)


@router.put("/{order_id}/status", response_model=OrderOut)
async def update_order_status(
    order_id: int,
    update: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新订单状态（待确认 -> 预订 -> 已完成，可退回）"""
    if update.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"无效状态，可选：{VALID_STATUSES}")

    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    order.status = update.status
    db.commit()
    db.refresh(order)

    username = _username_of(db, order)
    await broadcast_order_status_changed(order, username)
    return _serialize_order(order, username)
