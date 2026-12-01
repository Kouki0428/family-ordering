"""SQLite 数据库连接与表初始化"""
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


def init_db():
    """初始化数据库表结构"""
    from app.models import Menu, Order, User  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_orders_table()
