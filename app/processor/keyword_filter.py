import re
import logging
from difflib import SequenceMatcher

from app.config import Config

logger = logging.getLogger("processor.keyword_filter")


def match_keywords(records):
    """Score and filter records based on three-tier keyword matching.

    Returns only records that match, with 'category' and 'matched_keywords' set.
    """
    tier1 = Config.TIER1_KEYWORDS
    tier2 = Config.TIER2_KEYWORDS
    exclude = Config.EXCLUDE_KEYWORDS

    results = []
    for rec in records:
        title = rec.get("title", "")
        # Only match against title to avoid false positives from
        # platform names in description (e.g. "数字化采购平台")
        text = title

        # Count matches
        t1_matches = [kw for kw in tier1 if kw in text]
        t2_matches = [kw for kw in tier2 if kw in text]
        ex_matches = [kw for kw in exclude if kw in text]

        score = len(t1_matches) * 3 + len(t2_matches) * 1

        # Discard if exclusion keywords hit and no Tier 1 match
        if ex_matches and not t1_matches:
            continue

        # Keep only records with at least 1 point
        if score < 1:
            continue

        all_matches = t1_matches + t2_matches
        rec["matched_keywords"] = list(set(all_matches))
        rec["category"] = "互联网设备" if score >= 3 else "互联网服务"
        results.append(rec)

    logger.info("keyword_filter: %d/%d records passed", len(results), len(records))
    return results


def deduplicate(records, existing_urls=None):
    """Remove duplicate records.

    Primary dedup: exact source_url match.
    Secondary dedup: fuzzy title match (ratio >= 0.85) within the batch.
    """
    if existing_urls is None:
        existing_urls = set()

    seen_urls = set(existing_urls)
    cleaned = []

    for rec in records:
        url = rec.get("source_url", "")
        title = rec.get("title", "")

        # Primary: exact URL match
        if url and url in seen_urls:
            continue

        # Secondary: fuzzy title match within batch
        is_dup = False
        for kept in cleaned:
            kept_title = kept.get("title", "")
            if _similar(title, kept_title, threshold=0.85):
                is_dup = True
                break

        if not is_dup:
            seen_urls.add(url)
            cleaned.append(rec)

    removed = len(records) - len(cleaned)
    if removed:
        logger.info("deduplicator: removed %d duplicates, %d unique", removed, len(cleaned))
    return cleaned


def _similar(a, b, threshold=0.85):
    if not a or not b:
        return False
    # Fast path: exact match
    if a == b:
        return True
    # Strip common prefix noise
    a_clean = re.sub(r"[【】\[\]（）\(\)\s]", "", a)
    b_clean = re.sub(r"[【】\[\]（）\(\)\s]", "", b)
    if a_clean == b_clean:
        return True
    return SequenceMatcher(None, a_clean, b_clean).ratio() >= threshold


def normalize(record):
    """Clean and normalize a single record's fields."""
    if record.get("title"):
        record["title"] = record["title"].strip()
    if record.get("description"):
        desc = record["description"].strip()
        record["description"] = desc[:500] if len(desc) > 500 else desc
    if record.get("budget_amount"):
        try:
            record["budget_amount"] = float(record["budget_amount"])
        except (ValueError, TypeError):
            record["budget_amount"] = None
    return record
