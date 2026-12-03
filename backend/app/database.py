"""SQLite 数据库连接与表初始化"""
import json
import os
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base

# 默认把数据库放在项目 data 目录；Docker 环境通过 DB_PATH 覆盖为 /data/ordering.db
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = os.environ.get("DB_PATH", str(BASE_DIR / "data" / "ordering.db"))
DATABASE_URL = f"sqlite:///{DB_PATH}"

# 确保数据目录存在
os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI 依赖注入：获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_orders_table():
    """兼容旧数据库：缺列时逐个 ALTER（SQLite 不支持 ADD COLUMN IF NOT EXISTS）"""
    with engine.begin() as conn:
        tables = {
            row[0]
            for row in conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        }
        if "orders" not in tables:
            return

        columns = {row[1] for row in conn.execute(text("PRAGMA table_info(orders)"))}
        if "meal_type" not in columns:
            conn.execute(
                text("ALTER TABLE orders ADD COLUMN meal_type VARCHAR(20) DEFAULT '早餐'")
            )
        if "meal_time" not in columns:
            # 用餐时间：按餐段补默认值，历史订单也需要能显示
            conn.execute(text("ALTER TABLE orders ADD COLUMN meal_time VARCHAR(10) DEFAULT ''"))
            defaults = {"早餐": "07:00", "午餐": "13:00", "晚餐": "18:00", "夜宵": "00:00"}
            for meal, time_value in defaults.items():
                conn.execute(
                    text("UPDATE orders SET meal_time = :t WHERE meal_type = :m AND (meal_time IS NULL OR meal_time = '')"),
                    {"t": time_value, "m": meal},
                )
        if "meal_date" not in columns:
            # 用餐日期：历史订单留空，前端按「今天」展示，不篡改历史数据
            conn.execute(text("ALTER TABLE orders ADD COLUMN meal_date VARCHAR(10) DEFAULT ''"))
        if "cancelled" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN cancelled BOOLEAN DEFAULT 0"))


def _migrate_users_table():
    """用户表加通知偏好列（幂等）"""
    with engine.begin() as conn:
        tables = {row[0] for row in conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))}
        if "users" not in tables:
            return
        columns = {row[1] for row in conn.execute(text("PRAGMA table_info(users)"))}
        if "notify_email" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN notify_email VARCHAR(120) DEFAULT ''"))
        if "notify_types" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN notify_types JSON DEFAULT '[]'"))
        if "notify_system" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN notify_system BOOLEAN DEFAULT 1"))
        if "notify_system_types" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN notify_system_types JSON DEFAULT '[]'"))


def _migrate_order_items():
    """把历史订单的菜品 JSON 补上四区字段（幂等）"""
    legacy_map = {"待确认": "待掌勺", "预订": "制作中", "已完成": "已完成"}
    with engine.begin() as conn:
        tables = {
            row[0]
            for row in conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        }
        if "orders" not in tables:
            return
        rows = conn.execute(text("SELECT id, status, items FROM orders")).fetchall()
        for order_id, status, raw_items in rows:
            try:
                items = json.loads(raw_items) if isinstance(raw_items, str) else raw_items
            except (ValueError, TypeError):
                continue
            if not isinstance(items, list):
                continue
            default_zone = legacy_map.get(status, "待掌勺")
            changed = False
            for item in items:
                if not isinstance(item, dict) or "zone" in item:
                    continue
                item["assignee_id"] = None
                item["assignee_name"] = None
                item["zone"] = default_zone
                item["claimed_by"] = None
                changed = True
            if changed:
                conn.execute(
                    text("UPDATE orders SET items = :items WHERE id = :id"),
                    {"items": json.dumps(items, ensure_ascii=False), "id": order_id},
                )


def _seed_sync_state():
    """初始化同步版本号：INSERT OR IGNORE 幂等，不覆盖已有版本"""
    with engine.begin() as conn:
        for key in ("menus", "orders", "history", "users", "settings"):
            conn.execute(
                text("INSERT OR IGNORE INTO sync_state (key, version) VALUES (:k, 0)"),
                {"k": key},
            )


def init_db():
    """初始化数据库表结构"""
    from app.models import Menu, Order, Setting, SyncState, User  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_orders_table()
    _migrate_users_table()
    _migrate_order_items()
    _seed_sync_state()
