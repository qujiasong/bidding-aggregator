import csv
import io
import json
import logging
import os
import re
from collections import Counter
from datetime import date, datetime, timedelta

from flask import render_template, request, Response, redirect, url_for, session, jsonify
from sqlalchemy import func, desc

from app.config import Config
from app.models import db, BiddingNotice, ScrapeLog
from app.web import bp
from app.web.auth import requires_auth, check_auth

# ━━━━━━ JSON-based per-user data ━━━━━━
DATA_DIR = os.path.join(Config.BASE_DIR, "data")


def _load_json(filename, default):
    path = os.path.join(DATA_DIR, filename)
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return default


def _save_json(filename, data):
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False)


def _load_starred():
    return set(_load_json("starred.json", []))


def _save_starred(ids):
    _save_json("starred.json", sorted(list(ids)))


def _load_subscriptions():
    return _load_json("subscriptions.json", {"keywords": [], "email": Config.EMAIL_TO})


def _save_subscriptions(data):
    _save_json("subscriptions.json", data)


def _match_subscriptions(notices, keywords):
    """Return notices that match any subscribed keyword."""
    if not keywords:
        return []
    matched = []
    for n in notices:
        kw_text = " ".join(n.get_keywords()) + " " + (n.title or "")
        if any(k.lower() in kw_text.lower() for k in keywords):
            matched.append(n)
    return matched


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if check_auth(username, password):
            session["logged_in"] = True
            next_url = request.args.get("next", url_for("web.index"))
            return redirect(next_url)
        error = "用户名或密码错误"

    # Aggregate stats for hero panel
    today_new = BiddingNotice.query.filter_by(fetch_date=date.today(), is_new=True).count()
    total_count = BiddingNotice.query.count()
    subs = _load_json("subscriptions.json", {"keywords": [], "email": Config.EMAIL_TO})
    sub_keywords = subs.get("keywords", []) if subs else []

    return render_template("login.html", error=error,
                           today_new=today_new, total_count=total_count,
                           sub_keywords=sub_keywords)


@bp.route("/logout")
def logout():
    session.pop("logged_in", None)
    return redirect(url_for("web.login"))


@bp.route("/")
@requires_auth
def index():
    today = date.today()
    category = request.args.get("category", "")
    week_ago = today - timedelta(days=7)
    month_ago = today.replace(day=1)

    # === KPI Data ===
    today_new = BiddingNotice.query.filter_by(fetch_date=today, is_new=True).count()
    yesterday_new = BiddingNotice.query.filter_by(fetch_date=today - timedelta(days=1), is_new=True).count()
    week_count = BiddingNotice.query.filter(BiddingNotice.fetch_date >= week_ago).count()
    month_count = BiddingNotice.query.filter(BiddingNotice.fetch_date >= month_ago).count()
    total_count = BiddingNotice.query.count()

    # Category counts
    device_count = BiddingNotice.query.filter_by(category="互联网设备").count()
    service_count = BiddingNotice.query.filter_by(category="互联网服务").count()

    # Today's notices
    query = BiddingNotice.query.filter_by(fetch_date=today, is_new=True)
    if category:
        query = query.filter_by(category=category)
    notices = query.order_by(desc(BiddingNotice.created_at)).limit(50).all()

    # === 7-Day Trend ===
    trend_data = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        cnt = BiddingNotice.query.filter_by(fetch_date=d, is_new=True).count()
        trend_data.append({"date": d.strftime("%m/%d"), "count": cnt})

    # === Top Regions ===
    regions = (
        db.session.query(BiddingNotice.region, func.count(BiddingNotice.id))
        .filter(BiddingNotice.region.isnot(None), BiddingNotice.region != "")
        .group_by(BiddingNotice.region)
        .order_by(func.count(BiddingNotice.id).desc())
        .limit(8).all()
    )

    # === Top Keywords ===
    all_notices = BiddingNotice.query.all()
    keyword_counter = Counter()
    for n in all_notices:
        for kw in n.get_keywords():
            keyword_counter[kw] += 1
    top_keywords = keyword_counter.most_common(8)
    max_kw_count = top_keywords[0][1] if top_keywords else 1

    # === Category Distribution ===
    category_data = [
        {"name": "互联网设备", "count": device_count, "pct": round(device_count / max(total_count, 1) * 100, 1)},
        {"name": "互联网服务", "count": service_count, "pct": round(service_count / max(total_count, 1) * 100, 1)},
    ]

    # === Weekly hotspot: most active day ===
    best_day = max(trend_data, key=lambda x: x["count"]) if trend_data else {"date": "-", "count": 0}

    # === Today vs yesterday trend ===
    if yesterday_new > 0:
        daily_change = round((today_new - yesterday_new) / yesterday_new * 100, 1)
    else:
        daily_change = 100 if today_new > 0 else 0

    # === Starred items ===
    starred_ids = _load_starred()
    starred_notices = (
        BiddingNotice.query
        .filter(BiddingNotice.id.in_(starred_ids))
        .order_by(desc(BiddingNotice.publish_date))
        .limit(20).all()
    ) if starred_ids else []

    # === Subscription matches ===
    subs = _load_subscriptions()
    sub_keywords = subs.get("keywords", [])
    sub_matches = _match_subscriptions(notices, sub_keywords) if sub_keywords else []

    # === Procurement type breakdown ===
    proc_type_counts = dict(
        db.session.query(BiddingNotice.procurement_type, func.count(BiddingNotice.id))
        .filter(BiddingNotice.procurement_type.isnot(None), BiddingNotice.procurement_type != "")
        .group_by(BiddingNotice.procurement_type)
        .order_by(func.count(BiddingNotice.id).desc())
        .limit(6).all()
    )

    # === Budget distribution ===
    budget_ranges = [
        ("10万以下", 0, 10),
        ("10-50万", 10, 50),
        ("50-100万", 50, 100),
        ("100-500万", 100, 500),
        ("500万以上", 500, 999999),
    ]
    budget_stats = []
    for label, lo, hi in budget_ranges:
        cnt = BiddingNotice.query.filter(
            BiddingNotice.budget_amount.isnot(None),
            BiddingNotice.budget_amount > 0,
            BiddingNotice.budget_amount >= lo,
            BiddingNotice.budget_amount < hi,
        ).count()
        budget_stats.append({"label": label, "count": cnt})
    max_budget_cnt = max((b["count"] for b in budget_stats), default=1)

    return render_template(
        "index.html",
        today=today,
        notices=notices,
        category=category,
        # KPIs
        today_new=today_new,
        daily_change=daily_change,
        week_count=week_count,
        month_count=month_count,
        total_count=total_count,
        device_count=device_count,
        service_count=service_count,
        # Analytics
        trend_data=trend_data,
        top_regions=regions,
        top_keywords=top_keywords,
        max_kw_count=max_kw_count,
        category_data=category_data,
        best_day=best_day,
        max_trend=max(d["count"] for d in trend_data) if trend_data else 1,
        # P1 additions
        starred_ids=starred_ids,
        starred_notices=starred_notices,
        sub_keywords=sub_keywords,
        sub_matches=sub_matches,
        proc_type_counts=proc_type_counts,
        budget_stats=budget_stats,
        max_budget_cnt=max_budget_cnt,
    )


@bp.route("/search")
@requires_auth
def search():
    q = request.args.get("q", "").strip()
    source = request.args.get("source", "")
    category = request.args.get("category", "")
    region = request.args.get("region", "").strip()
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    sort = request.args.get("sort", "date")  # date | score | title
    page = request.args.get("page", 1, type=int)
    per_page = 25

    query = BiddingNotice.query

    if q:
        search_term = f"%{q}%"
        query = query.filter(
            db.or_(
                BiddingNotice.title.like(search_term),
                BiddingNotice.description.like(search_term),
                BiddingNotice.procurement_org.like(search_term),
            )
        )
    if source:
        query = query.filter_by(source=source)
    if category:
        query = query.filter_by(category=category)
    if region:
        query = query.filter_by(region=region)
    if date_from:
        try:
            d = datetime.strptime(date_from, "%Y-%m-%d").date()
            query = query.filter(BiddingNotice.publish_date >= d)
        except ValueError:
            pass
    if date_to:
        try:
            d = datetime.strptime(date_to, "%Y-%m-%d").date()
            query = query.filter(BiddingNotice.publish_date <= d)
        except ValueError:
            pass

    # Sort
    if sort == "title":
        query = query.order_by(BiddingNotice.title)
    elif sort == "score":
        query = query.order_by(desc(BiddingNotice.category), desc(BiddingNotice.created_at))
    else:
        query = query.order_by(desc(BiddingNotice.publish_date), desc(BiddingNotice.created_at))

    total = query.count()
    notices = (
        query
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    total_pages = max(1, (total + per_page - 1) // per_page)

    # Enrich notices with computed score
    tier1_set = set(Config.TIER1_KEYWORDS)
    for n in notices:
        kw_list = n.get_keywords()
        t1 = sum(1 for kw in kw_list if kw in tier1_set)
        t2 = len(kw_list) - t1
        score = t1 * 3 + t2 * 1
        # Attach computed attributes (not persisted)
        n._score = score
        n._score_label = "高价值" if score >= 6 else ("中等" if score >= 3 else "一般")

    # Stats for sidebar
    source_stats = dict(
        db.session.query(BiddingNotice.source, func.count(BiddingNotice.id))
        .group_by(BiddingNotice.source).all()
    )
    category_stats = dict(
        db.session.query(BiddingNotice.category, func.count(BiddingNotice.id))
        .filter(BiddingNotice.category.isnot(None))
        .group_by(BiddingNotice.category).all()
    )
    region_stats = dict(
        db.session.query(BiddingNotice.region, func.count(BiddingNotice.id))
        .filter(BiddingNotice.region.isnot(None), BiddingNotice.region != "")
        .group_by(BiddingNotice.region)
        .order_by(func.count(BiddingNotice.id).desc()).all()
    )
    # Keyword stats for quick filter pills
    all_kw = Counter()
    for n in BiddingNotice.query.limit(500).all():
        for kw in n.get_keywords():
            all_kw[kw] += 1
    top_keywords = all_kw.most_common(12)

    starred_ids = _load_starred()

    return render_template(
        "search.html",
        notices=notices,
        starred_ids=starred_ids,
        q=q,
        source=source,
        category=category,
        region=region,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        page=page,
        total=total,
        total_pages=total_pages,
        per_page=per_page,
        source_stats=source_stats,
        category_stats=category_stats,
        region_stats=region_stats,
        top_keywords=top_keywords,
    )


@bp.route("/detail/<int:notice_id>")
@requires_auth
def detail(notice_id):
    notice = BiddingNotice.query.get_or_404(notice_id)

    # Score computation
    tier1_set = set(Config.TIER1_KEYWORDS)
    kw_list = notice.get_keywords()
    t1_kws = [kw for kw in kw_list if kw in tier1_set]
    t2_kws = [kw for kw in kw_list if kw not in tier1_set]
    score = len(t1_kws) * 3 + len(t2_kws) * 1
    max_score = 20
    score_pct = min(100, round(score / max_score * 100))
    score_level = "high" if score >= 6 else ("mid" if score >= 3 else "low")
    score_label = "高价值商机" if score >= 6 else ("中等价值" if score >= 3 else "一般项目")
    score_color = "#059669" if score >= 6 else ("#f59e0b" if score >= 3 else "#94a3b8")

    # Similar projects (same category)
    similar = (
        BiddingNotice.query
        .filter_by(category=notice.category)
        .filter(BiddingNotice.id != notice.id)
        .order_by(desc(BiddingNotice.publish_date))
        .limit(5).all()
    )

    # Same procurement org history
    org_projects = []
    if notice.procurement_org:
        org_projects = (
            BiddingNotice.query
            .filter_by(procurement_org=notice.procurement_org)
            .filter(BiddingNotice.id != notice.id)
            .order_by(desc(BiddingNotice.publish_date))
            .limit(5).all()
        )

    # Region stats
    region_count = 0
    region_rank = None
    region_bar_pct = 0
    if notice.region:
        region_count = BiddingNotice.query.filter_by(region=notice.region).count()
        region_bar_pct = min(100, region_count * 2)
        all_regions = (
            db.session.query(BiddingNotice.region, func.count(BiddingNotice.id))
            .filter(BiddingNotice.region.isnot(None), BiddingNotice.region != "")
            .group_by(BiddingNotice.region)
            .order_by(func.count(BiddingNotice.id).desc()).all()
        )
        for i, (r, cnt) in enumerate(all_regions, 1):
            if r == notice.region:
                region_rank = i
                break

    # Org total count
    org_total = 0
    if notice.procurement_org:
        org_total = BiddingNotice.query.filter_by(procurement_org=notice.procurement_org).count()

    # AI summary (real LLM if configured, otherwise rule-based)
    ai_summary, ai_powered = _ai_summary(notice, kw_list, t1_kws)

    # Risk assessment
    has_budget = notice.budget_amount and notice.budget_amount > 0
    is_high_value = score >= 6
    risk_items = []
    if not has_budget:
        risk_items.append("预算未明确，需评估实际投入规模")
    if notice.category == "互联网服务" and score < 3:
        risk_items.append("服务类项目匹配词较少，可能存在描述偏差")
    if not notice.procurement_org:
        risk_items.append("采购单位信息缺失，难以评估合作方背景")
    if len(kw_list) <= 1:
        risk_items.append("匹配关键词过少，分类置信度较低")

    starred_ids = _load_starred()

    return render_template(
        "detail.html",
        notice=notice,
        is_starred=notice.id in starred_ids,
        score=score,
        score_pct=score_pct,
        score_level=score_level,
        score_label=score_label,
        score_color=score_color,
        t1_kws=t1_kws,
        t2_kws=t2_kws,
        all_kws=kw_list,
        similar=similar,
        org_projects=org_projects,
        org_total=org_total,
        region_count=region_count,
        region_rank=region_rank,
        region_bar_pct=region_bar_pct,
        ai_summary=ai_summary,
        ai_powered=ai_powered,
        risk_items=risk_items,
        max_score=max_score,
    )


def _build_summary(notice, kw_list, t1_kws):
    """Generate rule-based AI-style project summary."""
    parts = []

    # Intro
    org = notice.procurement_org or "采购单位"
    region = notice.region or "相关地区"
    cat = notice.category or "IT项目"
    parts.append(f"{org}于{region}发布{cat}采购项目「{notice.title[:60]}」")

    # Keyword analysis
    if t1_kws:
        parts.append(f"涉及核心硬件/设备关键词：{'、'.join(t1_kws[:6])}")
    if len(kw_list) > len(t1_kws):
        other = [kw for kw in kw_list if kw not in t1_kws]
        if other:
            parts.append(f"关联技术方向：{'、'.join(other[:6])}")

    # Budget
    if notice.budget_amount and notice.budget_amount > 0:
        parts.append(f"预算金额约{notice.budget_amount:.2f}万元，具备一定采购规模")
    else:
        parts.append("建议进一步了解项目预算及实施周期")

    # Procurement type
    if notice.procurement_type:
        parts.append(f"采购方式为{notice.procurement_type}")

    return "。".join(parts) + "。"


def _ai_summary(notice, kw_list, t1_kws):
    """Generate AI project summary. Falls back to rule-based if API not configured."""
    if not Config.AI_ENABLED:
        return _build_summary(notice, kw_list, t1_kws), False

    import requests as req

    org = notice.procurement_org or "未公开"
    region = notice.region or "未公开"
    budget = f"{notice.budget_amount:.0f}万元" if notice.budget_amount else "未公开"
    cat = notice.category or "IT项目"
    proc_type = notice.procurement_type or "未公开"
    desc = (notice.description or notice.full_text_snippet or "")[:800]

    prompt = f"""你是一个IT招投标分析专家。请用3-5句话简体中文总结以下招标项目，要求：
1. 一句话概括这是什么项目
2. 指出关键技术/设备需求
3. 评估项目规模（根据预算或内容判断）
4. 给出一个简单的投标建议

项目信息：
- 标题：{notice.title[:200]}
- 采购单位：{org}
- 地区：{region}
- 预算：{budget}
- 分类：{cat}
- 采购方式：{proc_type}
- 关键词：{', '.join(kw_list[:10])}
- 描述：{desc}

请直接输出摘要，不要使用"我来总结一下"等开场白。"""

    try:
        resp = req.post(
            Config.AI_API_URL,
            headers={
                "Authorization": f"Bearer {Config.AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": Config.AI_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 300,
                "temperature": 0.3,
            },
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            text = data["choices"][0]["message"]["content"].strip()
            return text, True
        else:
            logger = logging.getLogger("web")
            logger.warning("AI API returned %d: %s", resp.status_code, resp.text[:200])
            return _build_summary(notice, kw_list, t1_kws), False
    except Exception as e:
        logger = logging.getLogger("web")
        logger.warning("AI API call failed: %s", e)
        return _build_summary(notice, kw_list, t1_kws), False


@bp.route("/star/<int:notice_id>", methods=["POST"])
@requires_auth
def star(notice_id):
    ids = _load_starred()
    ids.add(notice_id)
    _save_starred(ids)
    return jsonify({"status": "ok", "starred": True})


@bp.route("/unstar/<int:notice_id>", methods=["POST"])
@requires_auth
def unstar(notice_id):
    ids = _load_starred()
    ids.discard(notice_id)
    _save_starred(ids)
    return jsonify({"status": "ok", "starred": False})


@bp.route("/subscriptions", methods=["GET", "POST"])
@requires_auth
def subscriptions():
    if request.method == "POST":
        keywords_text = request.form.get("keywords", "")
        keywords = [kw.strip() for kw in keywords_text.split(",") if kw.strip()]
        email = request.form.get("email", Config.EMAIL_TO).strip()
        _save_subscriptions({"keywords": keywords, "email": email})
        return redirect(url_for("web.subscriptions"))
    subs = _load_subscriptions()
    return render_template("subscriptions.html", subs=subs)


@bp.route("/export")
@requires_auth
def export_csv():
    q = request.args.get("q", "").strip()
    source = request.args.get("source", "")
    category = request.args.get("category", "")

    query = BiddingNotice.query
    if q:
        search_term = f"%{q}%"
        query = query.filter(
            db.or_(
                BiddingNotice.title.like(search_term),
                BiddingNotice.description.like(search_term),
            )
        )
    if source:
        query = query.filter_by(source=source)
    if category:
        query = query.filter_by(category=category)

    notices = query.order_by(desc(BiddingNotice.publish_date)).limit(500).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["标题", "来源", "链接", "发布日期", "采购单位", "采购方式", "预算(万元)", "地区", "分类", "匹配关键词"])
    for n in notices:
        writer.writerow([
            n.title,
            n.source,
            n.source_url,
            n.publish_date.isoformat() if n.publish_date else "",
            n.procurement_org or "",
            n.procurement_type or "",
            n.budget_amount or "",
            n.region or "",
            n.category or "",
            ", ".join(n.get_keywords()),
        ])

    output.seek(0)
    return Response(
        output.getvalue().encode("utf-8-sig"),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename=bidding_export_{date.today()}.csv"},
    )
