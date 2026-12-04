"""订单管理 API：菜品级四区流转（待认领 / 待掌勺 / 制作中 / 已完成）"""
import asyncio
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.database import get_db
from app.mail import send_notification
from app.models import Menu, Order, User
from app.routers.sync import bump
from app.websocket import manager

router = APIRouter(prefix="/api/orders", tags=["orders"])

MEAL_TYPES = ("早餐", "午餐", "晚餐", "夜宵", "其它")
MEAL_TIMES = {"早餐": "07:00", "午餐": "13:00", "晚餐": "18:00", "夜宵": "00:00", "其它": ""}
CANCELLED = "已取消"
DONE_KEEP_HOURS = 8  # 完成菜品在后厨看板保留时长
ZONE_CLAIM = "待认领"
ZONE_COOK = "待掌勺"
ZONE_MAKING = "制作中"
ZONE_DONE = "已完成"
ZONE_CANCELLED = "已取消"  # 菜品级超时自动取消
ZONES = (ZONE_CLAIM, ZONE_COOK, ZONE_MAKING, ZONE_DONE, ZONE_CANCELLED)
ACTIVE_ZONES = (ZONE_CLAIM, ZONE_COOK, ZONE_MAKING)
# 超时规则：待认领/待掌勺 超过用餐时间 N 小时自动取消；制作中 超过 N 小时自动完成
CANCEL_AFTER_MEAL_HOURS = 24
AUTO_DONE_AFTER_MAKING_HOURS = 24
VALID_STATUSES = ("待确认", "预订", "已完成", ZONE_CLAIM, ZONE_COOK, ZONE_MAKING, ZONE_DONE)


class OrderItem(BaseModel):
    menu_id: int
    name: str
    quantity: int = 1
    assignee_id: Optional[int] = None  # None = 全体


class OrderCreate(BaseModel):
    items: List[OrderItem]
    note: str = ""
    meal_type: str = "早餐"
    meal_date: str = ""
    meal_time: str = ""


class OrderStatusUpdate(BaseModel):
    status: str


class ItemZoneUpdate(BaseModel):
    zone: str


class ItemRatingUpdate(BaseModel):
    stars: int = Field(..., ge=1, le=5)
    comment: str = Field("", max_length=200)


class OrderOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    status: str
    meal_type: str = "早餐"
    meal_date: str = ""
    meal_time: str = ""
    items: List[dict]
    note: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


def _item_zone(assignee_id: Optional[int], orderer_id: Optional[int]) -> str:
    """全体、或点菜人本人是用餐人 -> 直接待掌勺；指定他人 -> 待认领"""
    if assignee_id is None or assignee_id == orderer_id:
        return ZONE_COOK
    return ZONE_CLAIM


def _derive_status(items: List[dict]) -> str:
    # 已取消菜品不参与订单状态汇总
    zones = {i.get("zone", ZONE_COOK) for i in items if i.get("zone") != ZONE_CANCELLED}
    if not zones or all(z == ZONE_DONE for z in zones):
        return ZONE_DONE
    if ZONE_CLAIM in zones:
        return ZONE_CLAIM
    if ZONE_COOK in zones:
        return ZONE_COOK
    return ZONE_MAKING


def _done_at(item: dict, order: Order) -> Optional[datetime]:
    """菜品完成时间：优先 item 上的 done_at，兼容历史数据用订单 updated_at"""
    raw = item.get("done_at")
    if not raw:
        raw = order.updated_at
    if isinstance(raw, datetime):
        return raw
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _is_done_expired(item: dict, order: Order, now: datetime) -> bool:
    """已完成菜品是否超过保留时长"""
    if item.get("zone") != ZONE_DONE:
        return False
    done = _done_at(item, order)
    if not done:
        return False
    if done.tzinfo is not None:
        done = done.replace(tzinfo=None)
    return done < now - timedelta(hours=DONE_KEEP_HOURS)


def _normalize_items(order: Order) -> List[dict]:
    """兼容迁移未完成的历史数据"""
    legacy_map = {"待确认": ZONE_COOK, "预订": ZONE_MAKING, "已完成": ZONE_DONE}
    default = legacy_map.get(order.status, ZONE_COOK)
    result = []
    for item in order.items or []:
        if "zone" not in item:
            item = {
                **item,
                "assignee_id": None,
                "assignee_name": None,
                "zone": default,
                "claimed_by": None,
            }
        result.append(item)
    return result


def _serialize_order(order: Order, username: Optional[str] = None) -> dict:
    items = _normalize_items(order)
    return {
        "id": order.id,
        "user_id": order.user_id,
        "username": username,
        "status": CANCELLED if order.cancelled else _derive_status(items),
        "meal_type": order.meal_type or "早餐",
        "meal_date": order.meal_date or "",
        "meal_time": order.meal_time or MEAL_TIMES.get(order.meal_type, ""),
        "items": items,
        "note": order.note or "",
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }


def _username_of(db: Session, user_id: Optional[int]) -> Optional[str]:
    if not user_id:
        return None
    user = db.query(User).filter(User.id == user_id).first()
    return user.username if user else None


def _order_username(db: Session, order: Order) -> Optional[str]:
    return _username_of(db, order.user_id)


def _broadcast_order(order: Order, db: Session, event_type: str = "order_status_changed", extra: dict = None):
    username = _order_username(db, order)
    # 汇总被指定为用餐人的成员，供前端/APK 判断「给你点了菜」
    assignees = []
    for i in _normalize_items(order):
        aid = i.get("assignee_id")
        if aid is not None and not any(a["id"] == aid for a in assignees):
            assignees.append({"id": aid, "name": i.get("assignee_name") or ""})
    data = {
        "assignees": assignees,
        "order": {
            "id": order.id,
            "user_id": order.user_id,
            "status": CANCELLED if order.cancelled else _derive_status(_normalize_items(order)),
            "meal_type": order.meal_type or "早餐",
            "meal_date": order.meal_date or "",
            "meal_time": order.meal_time or MEAL_TIMES.get(order.meal_type, ""),
            "items": _normalize_items(order),
            "note": order.note or "",
            "username": username,
            "created_at": order.created_at.isoformat() if order.created_at else None,
            "updated_at": order.updated_at.isoformat() if order.updated_at else None,
        },
    }
    if extra:
        data.update(extra)
    return manager.broadcast({"type": event_type, "data": data})


def _order_summary(order: Order) -> str:
    """菜品摘要，用于邮件正文"""
    parts = [f"{i.get('name', '?')}×{i.get('quantity', 1)}" for i in _normalize_items(order)]
    date = order.meal_date or ""
    time = order.meal_time or MEAL_TIMES.get(order.meal_type, "")
    when = f"{date} {time}".strip()
    return f"餐段：{order.meal_type or '早餐'}" + (f" · {when}" if when else "") + "\n" + "、".join(parts)


def notify_mail(title: str, body: str, extra: str = "", event_type: str = "", exclude_user_ids: list = None, only_user_ids: list = None) -> None:
    """后台发邮件，不阻塞业务主流程"""
    asyncio.create_task(send_notification(
        title, body, extra, event_type=event_type,
        exclude_user_ids=exclude_user_ids, only_user_ids=only_user_ids,
    ))


async def broadcast_order_created(order: Order, db: Session):
    await _broadcast_order(order, db, "order_created")


@router.get("/active", response_model=List[OrderOut])
def list_active_orders(db: Session = Depends(get_db)):
    """后厨看板：返回所有含未完成菜品的订单（内网只读）"""
    now = datetime.utcnow()
    orders = db.query(Order).order_by(Order.created_at.asc()).all()
    result = []
    for order in orders:
        if order.cancelled:
            continue
        items = _normalize_items(order)
        # 已完成菜品超过保留时长的从看板剔除；保留期内的已完成菜品仍显示在「已完成」区
        kept = [i for i in items if not _is_done_expired(i, order, now)]
        if kept:
            serialized = _serialize_order(order, _order_username(db, order))
            serialized["items"] = kept
            result.append(serialized)
    return result


@router.get("/all", response_model=List[OrderOut])
def list_all_orders(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """所有订单（登录用户可见）"""
    orders = db.query(Order).order_by(Order.created_at.desc()).all()
    return [_serialize_order(order, _order_username(db, order)) for order in orders]


@router.get("/mine", response_model=List[OrderOut])
def list_my_orders(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """我下的单"""
    orders = (
        db.query(Order)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [_serialize_order(order, current_user.username) for order in orders]


@router.get("/to-claim", response_model=List[OrderOut])
def list_to_claim(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """待我认领的菜品所在订单"""
    orders = db.query(Order).order_by(Order.created_at.asc()).all()
    result = []
    for order in orders:
        if order.cancelled:
            continue
        items = _normalize_items(order)
        if any(
            i.get("zone") == ZONE_CLAIM and i.get("assignee_id") == current_user.id
            for i in items
        ):
            result.append(_serialize_order(order, _order_username(db, order)))
    return result


@router.get("/history")
def order_history(
    user_id: Optional[int] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    date: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """已完成菜品历史 + 格子图数据。按用餐人/年/月/日筛选。"""
    now = datetime.utcnow()
    users = db.query(User).order_by(User.id).all()
    user_names = {u.id: u.username for u in users}

    days: dict = {}
    records: list = []
    for order in db.query(Order).all():
        for item in _normalize_items(order):
            if item.get("zone") != ZONE_DONE:
                continue
            # 用餐人筛选
            eater_id = item.get("assignee_id")
            if user_id is not None and eater_id != user_id:
                continue
            # 完成时间
            done = _done_at(item, order)
            if not done:
                continue
            done = done.replace(tzinfo=None) if done.tzinfo else done
            if year and done.year != year:
                continue
            if month and done.month != month:
                continue
            if date and done.strftime("%Y-%m-%d") != date:
                continue
            day = done.strftime("%Y-%m-%d")
            days[day] = days.get(day, 0) + 1
            made_by = item.get("made_by") or item.get("done_by")
            records.append({
                "date": day,
                "time": done.strftime("%H:%M"),
                "order_id": order.id,
                "name": item.get("name", ""),
                "quantity": item.get("quantity", 1),
                "eater": user_names.get(eater_id, "全体") if eater_id else "全体",
                "eater_id": eater_id,
                "cook": user_names.get(made_by, "") if made_by else "",
            })
    records.sort(key=lambda r: (r["date"], r["time"]), reverse=True)
    return {
        "days": days,
        "records": records,
        "users": [{"id": u.id, "name": u.username} for u in users],
        "year": year or now.year,
    }


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return _serialize_order(order, _order_username(db, order))


@router.post("/", response_model=OrderOut)
async def create_order(
    order: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not order.items:
        raise HTTPException(status_code=400, detail="购物车为空")
    if order.meal_type not in MEAL_TYPES:
        raise HTTPException(status_code=400, detail=f"无效餐段，可选：{MEAL_TYPES}")
    meal_time = (order.meal_time or "").strip() or MEAL_TIMES[order.meal_type]
    try:
        datetime.strptime(meal_time, "%H:%M")
    except ValueError:
        raise HTTPException(status_code=400, detail="用餐时间格式无效，应为 HH:MM")

    # 用餐日期：默认今天；格式必须是 YYYY-MM-DD 且是合法日期
    meal_date = (order.meal_date or "").strip() or datetime.now().strftime("%Y-%m-%d")
    try:
        datetime.strptime(meal_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="用餐日期格式无效，应为 YYYY-MM-DD")

    items_data = []
    for item in order.items:
        if item.quantity < 1:
            raise HTTPException(status_code=400, detail="菜品数量至少为 1")
        menu = db.query(Menu).filter(Menu.id == item.menu_id).first()
        if not menu:
            raise HTTPException(status_code=400, detail=f"菜品 {item.menu_id} 不存在")
        assignee_name = None
        if item.assignee_id is not None:
            assignee = db.query(User).filter(User.id == item.assignee_id).first()
            if not assignee:
                raise HTTPException(status_code=400, detail=f"用餐人 {item.assignee_id} 不存在")
            assignee_name = assignee.username
        items_data.append(
            {
                "menu_id": item.menu_id,
                "name": item.name.strip() or menu.name,
                "quantity": item.quantity,
                "assignee_id": item.assignee_id,
                "assignee_name": assignee_name,
                "zone": _item_zone(item.assignee_id, current_user.id),
                "claimed_by": None,
            }
        )

    db_order = Order(
        user_id=current_user.id,
        status=ZONE_COOK,
        meal_type=order.meal_type,
        meal_date=meal_date,
        meal_time=meal_time,
        items=items_data,
        note=order.note or "",
    )
    db.add(db_order)
    bump(db, "orders")
    db.commit()
    db.refresh(db_order)

    await broadcast_order_created(db_order, db)
    # 被指定为用餐人的成员（排除下单人本人），单独发「有人给你点餐」
    eater_ids = sorted({i["assignee_id"] for i in items_data
                        if i.get("assignee_id") is not None and i["assignee_id"] != current_user.id})
    # 新报餐：排除下单人自己 + 已单独收到「有人给你点餐」的用餐人，避免重复
    notify_mail(
        f"新报餐 · #{db_order.id}",
        f"{current_user.username} 提交了新的报餐",
        _order_summary(db_order) + (f"\n备注：{db_order.note}" if db_order.note else ""),
        event_type="order_created",
        exclude_user_ids=eater_ids + [current_user.id],
    )
    if eater_ids:
        notify_mail(
            f"有人给你点餐 · #{db_order.id}",
            f"{current_user.username} 给你点了菜",
            _order_summary(db_order),
            event_type="assigned_to_you",
            only_user_ids=eater_ids,
        )
    return _serialize_order(db_order, current_user.username)


def _can_transition(item: dict, new_zone: str, user: User) -> bool:
    old = item.get("zone", ZONE_COOK)
    if new_zone == ZONE_COOK and old == ZONE_CLAIM:
        # 认领：只能由被指定的人或管理员操作
        return item.get("assignee_id") in (None, user.id) or user.is_admin
    if new_zone == ZONE_MAKING and old == ZONE_COOK:
        return True
    if new_zone == ZONE_DONE and old == ZONE_MAKING:
        return True
    return False


@router.put("/{order_id}/items/{item_index}", response_model=OrderOut)
async def update_item_zone(
    order_id: int,
    item_index: int,
    update: ItemZoneUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """菜品区流转：待认领->待掌勺->制作中->已完成"""
    if update.zone not in ZONES:
        raise HTTPException(status_code=400, detail=f"无效区，可选：{ZONES}")
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if order.cancelled:
        raise HTTPException(status_code=400, detail="订单已取消，不能继续操作")
    items = _normalize_items(order)
    if item_index < 0 or item_index >= len(items):
        raise HTTPException(status_code=404, detail="菜品不存在")

    item = items[item_index]
    if not _can_transition(item, update.zone, current_user):
        raise HTTPException(status_code=403, detail="当前状态不能这样流转，或你没有权限")

    old_zone = item.get("zone")
    # 待认领 -> 待掌勺 才算「接单」，给下单人单独推一条
    claimed = update.zone == ZONE_COOK and old_zone == ZONE_CLAIM
    item["zone"] = update.zone
    if update.zone == ZONE_COOK and old_zone == ZONE_CLAIM:
        item["claimed_by"] = current_user.id
    # 全体/点单人自己的菜会直接进「待掌勺」，没有认领动作；
    # 因此开始制作和出餐时都记录操作人，评价才能准确推给掌勺的人。
    if update.zone == ZONE_MAKING and old_zone == ZONE_COOK:
        item["made_by"] = current_user.id
        item["making_at"] = datetime.utcnow().isoformat()  # 超时自动完成的时间基准
    if update.zone == ZONE_DONE:
        item["done_at"] = datetime.utcnow().isoformat()
        item["done_by"] = current_user.id
    order.items = items
    order.status = _derive_status(items)
    flag_modified(order, "items")
    # 菜品完成会影响订单历史格子图；其余流转只影响订单状态
    bump(db, "orders", "history") if update.zone == ZONE_DONE else bump(db, "orders")
    db.commit()
    db.refresh(order)

    claim_extra = None
    if claimed:
        claim_extra = {
            "claim": {
                "order_id": order.id,
                "item_index": item_index,
                "item_name": item.get("name", "菜品"),
                "by": current_user.id,
                "by_name": current_user.username or "家人",
                "orderer_id": order.user_id,
            }
        }
    await _broadcast_order(order, db, "item_zone_changed", claim_extra)
    if claimed and order.user_id and order.user_id != current_user.id:
        notify_mail(
            f"有人接下你的报餐 · #{order.id}",
            f"{current_user.username or '家人'} 接下了你点的「{item.get('name', '菜品')}」",
            _order_summary(order),
            event_type="order_claimed",
            only_user_ids=[order.user_id],
        )
    # 只在整单完成时发邮件，避免每次流转都发（高频事件）
    if _derive_status(items) == ZONE_DONE:
        notify_mail(
            f"菜品已齐 · #{order.id}",
            f"{current_user.username} 完成了最后一道菜，可以开饭了",
            _order_summary(order),
            event_type="order_done",
        )
    return _serialize_order(order, _order_username(db, order))


@router.post("/{order_id}/items/{item_index}/rate", response_model=OrderOut)
async def rate_item(
    order_id: int,
    item_index: int,
    update: ItemRatingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """给已完成的菜品打星+评论；评价随订单 JSON 保存，并推送给制作人。"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if order.cancelled:
        raise HTTPException(status_code=400, detail="订单已取消，不能评价")
    items = _normalize_items(order)
    if item_index < 0 or item_index >= len(items):
        raise HTTPException(status_code=404, detail="菜品不存在")
    item = items[item_index]
    if item.get("zone") != ZONE_DONE:
        raise HTTPException(status_code=400, detail="菜品完成后才能评价")
    # 掌勺人 = 出餐人 > 开始制作人 > 认领人（全体菜没有认领动作）
    cook_id = item.get("done_by") or item.get("made_by") or item.get("claimed_by")
    # 评价只由用餐人做：明确指定的人才能评；「全体」则任何家人都能评，
    # 但掌勺人不能给自己做的菜打分。
    assignee_id = item.get("assignee_id")
    if assignee_id is None:
        if current_user.id == cook_id:
            raise HTTPException(status_code=403, detail="掌勺人不能给自己做的菜打分")
    elif assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="只有用餐人可以评价")

    item["rating"] = {
        "stars": update.stars,
        "comment": (update.comment or "").strip(),
        "by": current_user.id,
        "by_name": current_user.username,
        "at": datetime.utcnow().isoformat(),
    }
    order.items = items
    flag_modified(order, "items")
    bump(db, "orders")
    db.commit()
    db.refresh(order)

    await manager.broadcast({
        "type": "item_rated",
        "data": {
            "order_id": order.id,
            "item_index": item_index,
            "item_name": item.get("name"),
            "rating": item["rating"],
            "cook_id": cook_id,
            "cook_name": _username_of(db, cook_id),
        },
    })
    rating = item["rating"]
    notify_mail(
        f"收到菜品评价 · #{order.id}",
        f"{current_user.username} 评价了「{item.get('name', '菜品')}」",
        f"{rating.get('stars', 0)} 星\n{rating.get('comment', '暂无评语')}",
        event_type="item_rated",
    )
    return _serialize_order(order, _order_username(db, order))


@router.put("/{order_id}/status", response_model=OrderOut)
async def update_order_status(
    order_id: int,
    update: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """兼容旧接口：整单状态映射到所有菜品"""
    legacy_map = {
        "待确认": ZONE_COOK,
        "预订": ZONE_MAKING,
        "已完成": ZONE_DONE,
    }
    target = legacy_map.get(update.status, update.status)
    if target not in ZONES:
        raise HTTPException(status_code=400, detail=f"无效状态，可选：{VALID_STATUSES}")

    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if order.cancelled:
        raise HTTPException(status_code=400, detail="订单已取消，不能继续操作")
    items = _normalize_items(order)
    for item in items:
        if item.get("zone") != ZONE_DONE:
            item["zone"] = target
    order.items = items
    order.status = _derive_status(items)
    flag_modified(order, "items")
    bump(db, "orders", "history") if target == ZONE_DONE else bump(db, "orders")
    db.commit()
    db.refresh(order)

    await _broadcast_order(order, db)
    return _serialize_order(order, _order_username(db, order))


@router.delete("/{order_id}")
async def delete_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """物理删除订单（仅管理员）。用于管理页清理历史/错误订单。"""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="只有管理员可以删除订单")
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    had_done = any(
        i.get("zone") == ZONE_DONE for i in _normalize_items(order)
    )
    db.delete(order)
    bump(db, "orders", "history") if had_done else bump(db, "orders")
    db.commit()

    await manager.broadcast({
        "type": "order_deleted",
        "data": {"order_id": order_id},
    })
    return {"ok": True, "id": order_id}


@router.post("/{order_id}/cancel", response_model=OrderOut)
async def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """取消订单（所有登录用户均可）。已取消订单不再进入后厨/待认领列表。"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if order.cancelled:
        raise HTTPException(status_code=400, detail="订单已取消")
    # 已完成（全部菜品都做好）的订单不允许取消
    if _derive_status(order.items or []) == ZONE_DONE:
        raise HTTPException(status_code=400, detail="订单已完成，不能取消")

    order.cancelled = True
    bump(db, "orders")
    db.commit()
    db.refresh(order)

    await _broadcast_order(order, db, "order_cancelled")
    notify_mail(
        f"订单已取消 · #{order.id}",
        f"{current_user.username} 取消了一笔报餐",
        _order_summary(order),
        event_type="order_cancelled",
    )
    return _serialize_order(order, _order_username(db, order))


def _parse_dt(raw) -> Optional[datetime]:
    """解析 item 里的时间戳（ISO 字符串或 datetime）"""
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=None) if raw.tzinfo else raw
    if isinstance(raw, str):
        try:
            d = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return d.replace(tzinfo=None) if d.tzinfo else d
        except ValueError:
            return None
    return None


def _meal_datetime(order: Order) -> Optional[datetime]:
    """订单用餐时间 = meal_date + meal_time，缺日期则退回 created_at"""
    if order.meal_date:
        time_str = order.meal_time or MEAL_TIMES.get(order.meal_type, "07:00")
        try:
            return datetime.strptime(f"{order.meal_date} {time_str}", "%Y-%m-%d %H:%M")
        except ValueError:
            pass
    return order.created_at.replace(tzinfo=None) if order.created_at else None


def sweep_expired_items() -> dict:
    """后台扫描：超时菜品自动流转（静默，不推送通知）
    - 待认领/待掌勺：超过用餐时间 + 24h -> 已取消
    - 制作中：超过 making_at + 24h -> 已完成
    返回 {"cancelled": n, "done": n}
    """
    from app.database import SessionLocal

    now = datetime.utcnow()
    cancelled = 0
    done = 0
    db = SessionLocal()
    try:
        orders = db.query(Order).filter(Order.cancelled == False).all()
        for order in orders:
            items = _normalize_items(order)
            meal_dt = _meal_datetime(order)
            changed = False
            made_done = False
            for item in items:
                zone = item.get("zone")
                if zone in (ZONE_CLAIM, ZONE_COOK):
                    if not meal_dt:
                        continue
                    if now > meal_dt + timedelta(hours=CANCEL_AFTER_MEAL_HOURS):
                        item["zone"] = ZONE_CANCELLED
                        item["cancelled_at"] = now.isoformat()
                        item["auto_cancelled"] = True
                        cancelled += 1
                        changed = True
                elif zone == ZONE_MAKING:
                    making_at = _parse_dt(item.get("making_at"))
                    if not making_at:
                        continue  # 历史数据无时间戳，跳过避免误判
                    if now > making_at + timedelta(hours=AUTO_DONE_AFTER_MAKING_HOURS):
                        item["zone"] = ZONE_DONE
                        item["done_at"] = now.isoformat()
                        item["auto_done"] = True
                        done += 1
                        changed = True
                        made_done = True
            if changed:
                order.items = items
                order.status = _derive_status(items)
                flag_modified(order, "items")
                # 自动取消/完成同样要递增版本，否则离线端永远不会更新
                bump(db, "history", "orders") if made_done else bump(db, "orders")
                db.commit()
        return {"cancelled": cancelled, "done": done}
    except Exception as e:
        db.rollback()
        print(f"[sweep] 超时扫描失败: {e}", flush=True)
        return {"cancelled": 0, "done": 0}
    finally:
        db.close()
