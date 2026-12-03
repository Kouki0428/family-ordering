"""邮件通知：把报餐/评价等消息发到邮箱，走公网，手机在外网也能收到。

发件配置存数据库 settings 表（管理员在管理页填写），环境变量作为首次初始值：
  MAIL_ENABLED / SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASSWORD / SMTP_USE_TLS / MAIL_TO

收件人：每个用户在「我的 → 通知」里设置 notify_email 和 notify_types，
只有勾选了对应消息类型的用户才会收到邮件。
"""
import asyncio
import os
import smtplib
import ssl
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Setting, User

SETTINGS_KEY = "mail_smtp"

# 默认配置：先取环境变量，让老部署平滑过渡
DEFAULT_CONFIG = {
    "enabled": os.environ.get("MAIL_ENABLED", "").lower() in ("1", "true", "yes"),
    "host": os.environ.get("SMTP_HOST", ""),
    "port": int(os.environ.get("SMTP_PORT", "465")),
    "user": os.environ.get("SMTP_USER", ""),
    "password": os.environ.get("SMTP_PASSWORD", ""),
    "tls": os.environ.get("SMTP_USE_TLS", "").lower() in ("1", "true", "yes"),
    "fallback_to": [a.strip() for a in os.environ.get("MAIL_TO", "").split(",") if a.strip()],
}


def get_config(db: Session = None) -> dict:
    """读取发件配置；数据库没有时用环境变量默认值"""
    own = db is None
    db = db or SessionLocal()
    try:
        row = db.query(Setting).filter(Setting.key == SETTINGS_KEY).first()
        if row and isinstance(row.value, dict):
            cfg = dict(DEFAULT_CONFIG)
            cfg.update(row.value)
            return cfg
        return dict(DEFAULT_CONFIG)
    finally:
        if own:
            db.close()


def save_config(db: Session, cfg: dict) -> dict:
    """保存发件配置（管理员调用）"""
    row = db.query(Setting).filter(Setting.key == SETTINGS_KEY).first()
    if not row:
        row = Setting(key=SETTINGS_KEY, value=cfg)
        db.add(row)
    else:
        row.value = cfg
    db.commit()
    return cfg


def enabled(db: Session = None) -> bool:
    cfg = get_config(db)
    return bool(cfg.get("enabled")) and bool(cfg.get("host") and cfg.get("user") and cfg.get("password"))


def _build_html(title: str, body: str, extra: str = "") -> str:
    esc = lambda s: (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    return f"""<!doctype html><html><body style="margin:0;padding:24px;background:#F4F1EB;font-family:-apple-system,Segoe UI,Roboto,sans-serif;color:#25414A">
  <div style="max-width:560px;margin:0 auto;background:#fff;border-radius:16px;padding:28px;box-shadow:0 8px 30px rgba(19,37,41,.08)">
    <div style="font-size:13px;letter-spacing:2px;color:#5C8C86;margin-bottom:8px">点餐 · 家庭通知</div>
    <h2 style="margin:0 0 16px;font-size:20px;color:#25414A">{esc(title)}</h2>
    <div style="font-size:15px;line-height:1.7;color:#3A545A">{esc(body)}</div>
    {f'<div style="margin-top:16px;padding:14px;background:#F4F8F6;border-radius:10px;font-size:14px;color:#3A545A;white-space:pre-wrap">{esc(extra)}</div>' if extra else ''}
    <div style="margin-top:24px;padding-top:16px;border-top:1px solid #E4EFEB;font-size:12px;color:#9AA8A6">此邮件由家庭点餐系统自动发送</div>
  </div>
</body></html>"""


def _send_sync(cfg: dict, recipients: list, title: str, body: str, extra: str = "") -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = Header(f"【点餐】{title}", "utf-8")
    msg["From"] = formataddr((str(Header("点餐", "utf-8")), cfg["user"]))
    msg["To"] = ", ".join(recipients)
    msg.attach(MIMEText(body + ("\n" + extra if extra else ""), "plain", "utf-8"))
    msg.attach(MIMEText(_build_html(title, body, extra), "html", "utf-8"))

    context = ssl.create_default_context()
    if cfg.get("tls"):
        with smtplib.SMTP(cfg["host"], int(cfg["port"]), timeout=10) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["user"], recipients, msg.as_string())
    else:
        with smtplib.SMTP_SSL(cfg["host"], int(cfg["port"]), timeout=10, context=context) as server:
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["user"], recipients, msg.as_string())


async def send_notification(
    title: str, body: str, extra: str = "", event_type: str = "",
    to_override: list = None, exclude_user_ids: list = None, only_user_ids: list = None,
) -> None:
    """异步发通知邮件。未启用或无收件人静默跳过，绝不影响主流程。

    event_type 对应 notify_types 里的值；为空表示该事件所有人都能收到。
    to_override 用于测试邮件等指定收件人的场景。
    exclude_user_ids 用于排除某些用户（如「给你点了菜」单独发时排除普通新报餐）。
    only_user_ids 用于只发给指定用户（配合「给你点了菜」）。
    """
    db = SessionLocal()
    try:
        cfg = get_config(db)
        if not enabled(db):
            return

        if to_override is not None:
            recipients = to_override
        else:
            q = db.query(User).filter(User.notify_email.isnot(None), User.notify_email != "")
            users = q.all()
            recipients = []
            excluded = set(exclude_user_ids or [])
            only = set(only_user_ids or [])
            for u in users:
                if u.id in excluded:
                    continue
                if only and u.id not in only:
                    continue
                types = u.notify_types or []
                # 未设置偏好（空列表）默认接收所有；设置了则按勾选过滤
                if not types or not event_type or event_type in types:
                    recipients.append(u.notify_email)
            # 没有任何用户配置时，退回环境变量里的 MAIL_TO（兼容老部署）
            if not recipients:
                recipients = cfg.get("fallback_to", [])

        if not recipients:
            return
        await asyncio.to_thread(_send_sync, cfg, recipients, title, body, extra)
    except Exception as e:
        print(f"[mail] 发送失败: {e}", flush=True)
    finally:
        db.close()
