import json
import logging
import os
import shutil
import sys
from datetime import date, datetime, timedelta

import click

from app.config import Config
from app.models import init_db, db, BiddingNotice, ScrapeLog
from app.scraper.bulletin import BulletinScraper
from app.scraper.ccgp import CCGPScraper
from app.scraper.fallback_api import FallbackAPIScraper
from app.processor.keyword_filter import match_keywords, deduplicate, normalize
from app.emailer.smtp_client import send_daily_email, send_subscription_alert

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.FileHandler("logs/scraper.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("cli")


def _get_flask_app():
    from app import create_app
    return create_app()


@click.group()
def cli():
    """Bidding Aggregator CLI — 互联网招标信息聚合工具"""


@cli.command(name="init-db")
def init_db_cmd():
    """Initialize the database and create all tables."""
    app = _get_flask_app()
    with app.app_context():
        db.create_all()
    click.echo("Database initialized successfully.")


@cli.command(name="backup-db")
def backup_db_cmd():
    """Backup the SQLite database (keep 7 days)."""
    db_path = Config.DATABASE_PATH
    if not os.path.exists(db_path):
        click.echo(f"Database not found at {db_path}")
        return

    backup_dir = os.path.join(os.path.dirname(db_path), "backups")
    os.makedirs(backup_dir, exist_ok=True)

    stamp = date.today().strftime("%Y%m%d")
    backup_path = os.path.join(backup_dir, f"bidding_{stamp}.db")
    shutil.copy2(db_path, backup_path)
    click.echo(f"Database backed up to {backup_path}")

    # Keep only last 7 days
    for fname in sorted(os.listdir(backup_dir)):
        fpath = os.path.join(backup_dir, fname)
        if fname.startswith("bidding_") and fname.endswith(".db"):
            # Extract date from filename
            try:
                fdate = datetime.strptime(fname[8:16], "%Y%m%d").date()
                if (date.today() - fdate).days > 7:
                    os.remove(fpath)
                    click.echo(f"Removed old backup: {fname}")
            except ValueError:
                pass


@cli.command()
def run():
    """Run the full scrape → process → email pipeline."""
    click.echo(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] Starting daily scrape run...")

    app = _get_flask_app()

    # Step 1: Scrape from free sources
    all_records = []
    scrape_results = []

    # Primary: national bidding bulletin board (free, no blocking)
    click.echo("  Scraping bulletin.cebpubservice.com...")
    bulletin_result = BulletinScraper().run()
    scrape_results.append(bulletin_result)
    if bulletin_result["records"]:
        for r in bulletin_result["records"]:
            r = normalize(r)
            all_records.append(r)

    # Secondary: ccgp.gov.cn for broader coverage
    if len(all_records) < 30:
        click.echo("  Scraping ccgp.gov.cn as supplement...")
        ccgp_result = CCGPScraper().run()
        scrape_results.append(ccgp_result)
        if ccgp_result["records"]:
            for r in ccgp_result["records"]:
                r = normalize(r)
                all_records.append(r)

    # Last resort: paid API fallback
    if not all_records and Config.FALLBACK_API_ENABLED:
        click.echo("  All free sources returned nothing, trying paid API fallback...")
        fallback = FallbackAPIScraper(api_key=Config.FALLBACK_API_KEY)
        result = fallback.run()
        scrape_results.append(result)
        if result["records"]:
            for r in result["records"]:
                r = normalize(r)
                all_records.append(r)

    click.echo(f"  Raw records fetched: {len(all_records)}")

    # Step 2: Keyword filtering
    filtered = match_keywords(all_records)
    click.echo(f"  After keyword filter: {len(filtered)}")

    # Step 3: Deduplication
    unique = deduplicate(filtered)
    click.echo(f"  After dedup: {len(unique)}")

    # Step 4: Save to database
    new_count = 0
    with app.app_context():
        today = date.today()

        # Mark previous records as not new
        db.session.query(BiddingNotice).filter(
            BiddingNotice.is_new == True,
            BiddingNotice.fetch_date < today,
        ).update({"is_new": False})

        existing_urls = set(
            row[0] for row in db.session.query(BiddingNotice.source_url).all()
        )

        for rec in unique:
            if rec.get("source_url") in existing_urls:
                continue
            notice = BiddingNotice(
                title=rec.get("title", ""),
                source=rec.get("source", "unknown"),
                source_url=rec.get("source_url", ""),
                publish_date=rec.get("publish_date", today),
                procurement_org=rec.get("procurement_org"),
                procurement_type=rec.get("procurement_type"),
                budget_amount=rec.get("budget_amount"),
                region=rec.get("region"),
                category=rec.get("category"),
                description=rec.get("description", ""),
                full_text_snippet=rec.get("full_text_snippet", rec.get("description", "")),
                fetch_date=today,
                is_new=True,
            )
            notice.set_keywords(rec.get("matched_keywords", []))
            db.session.add(notice)
            new_count += 1

        # Write scrape logs (new_count attributed to primary source)
        for sr in scrape_results:
            log = ScrapeLog(
                source=sr["source"],
                status=sr["status"],
                records_fetched=len(sr["records"]),
                records_new=new_count if sr is scrape_results[0] else 0,
                error_message=sr.get("error"),
                duration_seconds=sr["duration"],
            )
            db.session.add(log)

        db.session.commit()

    click.echo(f"  New records saved: {new_count}")

    # Step 5: Send email
    if Config.SMTP_USER and Config.EMAIL_TO:
        try:
            with app.app_context():
                notices = BiddingNotice.query.filter_by(is_new=True, fetch_date=today).all()
                if new_count > 0:
                    send_daily_email(notices)
                    click.echo(f"  Daily email sent to {Config.EMAIL_TO}")

                # Subscription matching email
                subs_path = os.path.join(Config.BASE_DIR, "data", "subscriptions.json")
                if os.path.exists(subs_path):
                    with open(subs_path) as f:
                        subs_data = json.load(f)
                    sub_keywords = subs_data.get("keywords", [])
                    sub_email = subs_data.get("email", Config.EMAIL_TO)
                    if sub_keywords and notices:
                        matched = []
                        for n in notices:
                            kw_text = " ".join(n.get_keywords()) + " " + (n.title or "")
                            if any(k.lower() in kw_text.lower() for k in sub_keywords):
                                matched.append(n)
                        if matched:
                            send_subscription_alert(matched, sub_keywords, sub_email)
                            click.echo(f"  Subscription alert sent to {sub_email} ({len(matched)} matches)")
        except Exception as e:
            logger.error("Failed to send email: %s", e)
            click.echo(f"  Email failed: {e}")
    else:
        click.echo("  Skipping email (SMTP not configured)")

    click.echo(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] Run complete.")


@cli.command()
def status():
    """Show scrape log for the last 7 days."""
    app = _get_flask_app()
    with app.app_context():
        week_ago = datetime.utcnow() - timedelta(days=7)
        logs = (
            ScrapeLog.query
            .filter(ScrapeLog.ran_at >= week_ago)
            .order_by(ScrapeLog.ran_at.desc())
            .all()
        )
        if not logs:
            click.echo("No scrape logs in the last 7 days.")
            return
        click.echo(f"{'Date':<20} {'Source':<18} {'Status':<10} {'Fetched':<8} {'New':<6} {'Duration':<8}")
        click.echo("-" * 72)
        for log in logs:
            click.echo(
                f"{log.ran_at.strftime('%Y-%m-%d %H:%M'):<20} "
                f"{log.source:<18} {log.status:<10} "
                f"{log.records_fetched:<8} {log.records_new:<6} "
                f"{log.duration_seconds or 0:.1f}s"
            )


@cli.command()
@click.option("--subject", default="", help="Alert subject")
@click.option("--body", default="", help="Alert body")
def alert(subject, body):
    """Send an alert email (used by cron on failure)."""
    if not Config.SMTP_USER or not Config.EMAIL_TO:
        click.echo("SMTP not configured, cannot send alert")
        return

    import smtplib
    from email.mime.text import MIMEText

    subject = subject or f"【告警】招标聚合工具异常 - {date.today()}"
    body = body or "抓取任务可能失败，请检查日志。"

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = Config.SMTP_USER
    msg["To"] = Config.EMAIL_TO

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
        click.echo(f"Alert sent to {Config.EMAIL_TO}")
    except Exception as e:
        click.echo(f"Failed to send alert: {e}")


@cli.command()
def test_email():
    """Send a test email to verify SMTP configuration."""
    app = _get_flask_app()
    with app.app_context():
        # Find some notices to include
        notices = BiddingNotice.query.order_by(BiddingNotice.created_at.desc()).limit(5).all()
        if not notices:
            click.echo("No notices in database. Creating a sample for testing.")
            notices = [
                BiddingNotice(
                    title="测试招标项目 - XX市政府互联网设备采购",
                    source="test",
                    source_url="#",
                    procurement_org="XX市政府采购中心",
                    region="北京",
                    category="互联网设备",
                    description="这是一个测试招标项目，用于验证邮件发送功能是否正常。",
                    fetch_date=date.today(),
                )
            ]
        send_daily_email(notices)
        click.echo(f"Test email sent to {Config.EMAIL_TO}")


if __name__ == "__main__":
    cli()
