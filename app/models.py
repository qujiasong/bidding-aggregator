import json
from datetime import date, datetime
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Index

db = SQLAlchemy()


class BiddingNotice(db.Model):
    __tablename__ = "bidding_notices"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.Text, nullable=False)
    source = db.Column(db.Text, nullable=False)
    source_url = db.Column(db.Text, nullable=False, unique=True)
    publish_date = db.Column(db.Date, nullable=True, index=True)
    procurement_org = db.Column(db.Text, nullable=True)
    procurement_type = db.Column(db.Text, nullable=True)
    budget_amount = db.Column(db.Float, nullable=True)
    region = db.Column(db.Text, nullable=True)
    category = db.Column(db.Text, nullable=True)
    matched_keywords = db.Column(db.Text, nullable=True)
    description = db.Column(db.Text, nullable=True)
    full_text_snippet = db.Column(db.Text, nullable=True)
    fetch_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    is_new = db.Column(db.Boolean, nullable=False, default=True)
    email_sent = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_publish_date", "publish_date"),
        Index("ix_fetch_date", "fetch_date"),
        Index("ix_source", "source"),
        Index("ix_is_new", "is_new"),
        Index("ix_category", "category"),
    )

    def set_keywords(self, keywords):
        self.matched_keywords = json.dumps(keywords, ensure_ascii=False)

    def get_keywords(self):
        if self.matched_keywords:
            return json.loads(self.matched_keywords)
        return []

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "source": self.source,
            "source_url": self.source_url,
            "publish_date": self.publish_date.isoformat() if self.publish_date else None,
            "procurement_org": self.procurement_org,
            "procurement_type": self.procurement_type,
            "budget_amount": self.budget_amount,
            "region": self.region,
            "category": self.category,
            "matched_keywords": self.get_keywords(),
            "description": self.description,
            "full_text_snippet": self.full_text_snippet,
            "fetch_date": self.fetch_date.isoformat() if self.fetch_date else None,
            "is_new": self.is_new,
        }


class ScrapeLog(db.Model):
    __tablename__ = "scrape_logs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    source = db.Column(db.Text, nullable=False)
    status = db.Column(db.Text, nullable=False)
    records_fetched = db.Column(db.Integer, default=0)
    records_new = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text, nullable=True)
    duration_seconds = db.Column(db.Float, nullable=True)
    ran_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


def init_db(app):
    db.init_app(app)
    with app.app_context():
        db.create_all()
