import logging
import smtplib
from datetime import date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import Config

logger = logging.getLogger("emailer")

TEMPLATE_DIR = "app/emailer/templates"


def send_subscription_alert(matched_notices, keywords, email_to):
    """Send targeted email for subscription keyword matches."""
    if not Config.SMTP_USER or not email_to:
        return

    subject = f"【订阅提醒】{date.today():%m月%d日} 匹配关键词 {', '.join(keywords[:3])} — {len(matched_notices)}条新项目"

    lines = [f"您订阅的关键词 {', '.join(keywords)} 今日匹配到 {len(matched_notices)} 条新招标项目：", ""]
    for n in matched_notices[:20]:
        budget_str = f" 预算¥{n.budget_amount:.0f}万" if n.budget_amount else ""
        region_str = f" [{n.region}]" if n.region else ""
        lines.append(f"● {n.title[:80]}")
        lines.append(f"  {n.procurement_org or '采购单位未公开'}{region_str}{budget_str} {n.publish_date}")
        lines.append("")

    if len(matched_notices) > 20:
        lines.append(f"... 共 {len(matched_notices)} 条，请登录平台查看全部。")

    body = "\n".join(lines)

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = Config.SMTP_USER
    msg["To"] = email_to

    try:
        if Config.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(Config.SMTP_HOST, Config.SMTP_PORT, timeout=30) as server:
                server.login(Config.SMTP_USER, Config.SMTP_PASS)
                server.sendmail(Config.SMTP_USER, email_to, msg.as_string())
        else:
            with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=30) as server:
                server.starttls()
                server.login(Config.SMTP_USER, Config.SMTP_PASS)
                server.sendmail(Config.SMTP_USER, email_to, msg.as_string())
        logger.info("Subscription alert sent: %s to %s", subject, email_to)
    except Exception as e:
        logger.exception("Failed to send subscription alert")
        raise


def send_daily_email(notices):
    if not Config.SMTP_USER or not Config.EMAIL_TO:
        logger.warning("SMTP not configured, skipping email")
        return

    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("daily_digest.html")

    device_notices = [n for n in notices if n.category == "互联网设备"]
    service_notices = [n for n in notices if n.category == "互联网服务"]

    html = template.render(
        today=date.today(),
        notices=notices,
        device_count=len(device_notices),
        service_count=len(service_notices),
        total=len(notices),
    )

    subject = f"【招标日报】{date.today():%Y年%m月%d日} - 互联网招标信息汇总（{len(notices)}条）"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = Config.SMTP_USER
    msg["To"] = Config.EMAIL_TO
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        if Config.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(Config.SMTP_HOST, Config.SMTP_PORT, timeout=30) as server:
                server.login(Config.SMTP_USER, Config.SMTP_PASS)
                server.sendmail(Config.SMTP_USER, Config.EMAIL_TO, msg.as_string())
        else:
            with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=30) as server:
                server.starttls()
                server.login(Config.SMTP_USER, Config.SMTP_PASS)
                server.sendmail(Config.SMTP_USER, Config.EMAIL_TO, msg.as_string())
        logger.info("Email sent: %s to %s", subject, Config.EMAIL_TO)
    except Exception as e:
        logger.exception("Failed to send email")
        raise
