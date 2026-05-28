import json
import logging
from datetime import date

from app.scraper.base import BaseScraper

logger = logging.getLogger("scraper.fallback")


class FallbackAPIScraper(BaseScraper):
    """Fallback scraper using third-party API when direct scraping fails.

    Supports pluggable API backends. Configured via config:
      FALLBACK_API_KEY  — API key
      FALLBACK_API_URL  — optional override endpoint
    """

    name = "fallback_api"
    API_URL = "https://eolink.o.apispace.com/bidding/bidding/search"

    def __init__(self, api_key=None, api_url=None):
        super().__init__()
        self.api_key = api_key
        if api_url:
            self.API_URL = api_url

    def fetch_today(self):
        if not self.api_key:
            logger.warning("fallback_api: no API key configured, skipping")
            return []

        today = date.today().isoformat()
        all_records = []

        keywords = ["互联网", "网络设备", "服务器"]
        for kw in keywords:
            records = self._query_api(kw, today, today)
            for r in records:
                if r not in all_records:
                    all_records.append(r)
            if len(all_records) >= 20:
                break

        return all_records

    def _query_api(self, keyword, start_date, end_date):
        headers = {
            "X-APISpace-Token": self.api_key,
            "Content-Type": "application/json",
        }
        body = {
            "keyword": keyword,
            "startDate": start_date,
            "endDate": end_date,
            "pageNum": 1,
            "pageSize": 20,
        }
        try:
            resp = self._post(self.API_URL, data=json.dumps(body))
            if not resp:
                return []
            # Update headers override for JSON
            resp = self.session.post(
                self.API_URL,
                json=body,
                headers=headers,
                timeout=self.timeout,
            )
            if resp.status_code != 200:
                return []
            return self.parse_list(resp.text)
        except Exception as e:
            logger.warning("fallback_api: query failed for keyword=%s: %s", keyword, e)
            return []

    def parse_list(self, html):
        records = []
        try:
            data = json.loads(html) if isinstance(html, str) else html
            items = data.get("data", {}).get("list", []) or data.get("result", {}).get("records", []) or data.get("data", [])
            if not isinstance(items, list):
                items = []
        except (json.JSONDecodeError, TypeError):
            items = []

        for item in items:
            try:
                title = item.get("title") or item.get("projectName") or item.get("name", "")
                url = item.get("url") or item.get("sourceUrl") or item.get("link", "")
                if not title and not url:
                    continue

                records.append({
                    "title": title,
                    "source_url": url,
                    "procurement_org": item.get("buyerName") or item.get("procurementOrg"),
                    "region": item.get("region") or item.get("area"),
                    "publish_date": item.get("publishDate") or item.get("pubDate"),
                    "procurement_type": item.get("bidType") or item.get("procurementType"),
                    "budget_amount": item.get("budget") or item.get("budgetAmount"),
                    "description": item.get("content") or item.get("description") or "",
                    "source": "fallback_api",
                })
            except Exception:
                continue

        logger.info("fallback_api: parsed %d records from API response", len(records))
        return records
