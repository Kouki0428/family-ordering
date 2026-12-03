"""邮件通知：把报餐/评价等消息发到邮箱，走公网，手机在外网也能收到。

配置通过环境变量注入（docker-compose）：
  MAIL_ENABLED=true
  SMTP_HOST=smtp.qq.com          # QQ: smtp.qq.com / 163: smtp.163.com / Outlook: smtp-mail.outlook.com
  SMTP_PORT=465                  # SSL 用 465；STARTTLS 用 587
  SMTP_USER=你的邮箱
  SMTP_PASSWORD=授权码           # 不是登录密码
  MAIL_TO=收件邮箱,多个用逗号分隔
  SMTP_USE_TLS=false             # true=STARTTLS(587)，false=SSL(465)
"""
import asyncio
import os
import smtplib
import ssl
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr


def enabled() -> bool:
    return os.environ.get("MAIL_ENABLED", "").lower() in ("1", "true", "yes")


def _config():
    return {
        "host": os.environ.get("SMTP_HOST", ""),
        "port": int(os.environ.get("SMTP_PORT", "465")),
        "user": os.environ.get("SMTP_USER", ""),
        "password": os.environ.get("SMTP_PASSWORD", ""),
        "to": [a.strip() for a in os.environ.get("MAIL_TO", "").split(",") if a.strip()],
        "tls": os.environ.get("SMTP_USE_TLS", "").lower() in ("1", "true", "yes"),
    }


def _build_html(title: str, body: str, extra: str = "") -> str:
    esc = lambda s: (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    return f"""<!doctype html><html><body style="margin:0;padding:24px;background:#F4F1EB;font-family:-apple-system,Segoe UI,Roboto,sans-serif;color:#25414A">
  <div style="max-width:560px;margin:0 auto;background:#fff;border-radius:16px;padding:28px;box-shadow:0 8px 30px rgba(19,37,41,.08)">
    <div style="font-size:13px;letter-spacing:2px;color:#5C8C86;margin-bottom:8px">点餐 · 家庭通知</div>
    <h2 style="margin:0 0 16px;font-size:20px;color:#25414A">{esc(title)}</h2>
    <div style="font-size:15px;line-height:1.7;color:#3A545A">{esc(body)}</div>
    {f'<div style="margin-top:16px;padding:14px;background:#F4F8F6;border-radius:10px;font-size:14px;color:#3A545A">{esc(extra)}</div>' if extra else ''}
    <div style="margin-top:24px;padding-top:16px;border-top:1px solid #E4EFEB;font-size:12px;color:#9AA8A6">此邮件由家庭点餐系统自动发送</div>
  </div>
</body></html>"""


def _send_sync(title: str, body: str, extra: str = "") -> None:
    cfg = _config()
    if not cfg["host"] or not cfg["user"] or not cfg["password"] or not cfg["to"]:
        return
    msg = MIMEMultipart("alternative")
    msg["Subject"] = Header(f"【点餐】{title}", "utf-8")
    msg["From"] = formataddr((str(Header("点餐", "utf-8")), cfg["user"]))
    msg["To"] = ", ".join(cfg["to"])
    msg.attach(MIMEText(body + ("\n" + extra if extra else ""), "plain", "utf-8"))
    msg.attach(MIMEText(_build_html(title, body, extra), "html", "utf-8"))

    context = ssl.create_default_context()
    if cfg["tls"]:
        # STARTTLS（587）
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=10) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["user"], cfg["to"], msg.as_string())
    else:
        # SSL（465）
        with smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=10, context=context) as server:
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["user"], cfg["to"], msg.as_string())


async def send_notification(title: str, body: str, extra: str = "") -> None:
    """异步发通知邮件；未启用或配置不全时静默跳过，绝不影响主流程。"""
    if not enabled():
        return
    try:
        await asyncio.to_thread(_send_sync, title, body, extra)
    except Exception as e:
        # 邮件失败不能影响业务，只记录日志
        print(f"[mail] 发送失败: {e}", flush=True)
