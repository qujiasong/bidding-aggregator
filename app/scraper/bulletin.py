"""
Free scraper for bulletin.cebpubservice.com (中国招标投标公共服务平台).

This is the official public bulletin board of the national bidding platform.
It returns server-rendered HTML with 6-column table rows per notice:
  Cell[0]: Title + detail link (via urlOpen uUID)
  Cell[1]: Industry category
  Cell[2]: Region 【province】
  Cell[3]: Source platform name
  Cell[4]: Publish date
  Cell[5]: Status
"""
import logging
import re
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup

from app.scraper.base import BaseScraper
from app.scraper.utils import random_delay

logger = logging.getLogger("scraper.bulletin")

BASE_URL = "https://bulletin.cebpubservice.com"
SEARCH_URL = f"{BASE_URL}/xxfbcmses/search/bulletin.html"

# Detail page URL pattern (SPA on ctbpsp.com)
DETAIL_URL_TMPL = "https://ctbpsp.com/#/bulletinDetail?uuid={uuid}&inpvalue=&dataSource=0&tenderAgency="


class BulletinScraper(BaseScraper):
    """Scrape the official national bidding bulletin board."""

    name = "bulletin"

    def fetch_today(self):
        all_records = []
        seen_urls = set()

        for page in range(1, 11):
            records = self._fetch_page(SEARCH_URL, page=page)
            if not records:
                break
            for r in records:
                key = r.get("source_url", "")
                if key and key not in seen_urls:
                    seen_urls.add(key)
                    all_records.append(r)
            if len(records) < 20:
                break
            if page < 10:
                random_delay()

        logger.info("bulletin: fetched %d total records", len(all_records))
        return all_records

    def _fetch_page(self, url, page=1):
        params = {}
        if page > 1:
            params["page"] = str(page)

        referer = SEARCH_URL if page > 1 else BASE_URL + "/"
        resp = self._get(url, params=params, referer=referer)
        if not resp:
            return []

        return self.parse_list(resp.text)

    def parse_list(self, html):
        soup = BeautifulSoup(html, "html.parser")
        records = []

        rows = soup.select("table tr")
        for row in rows:
            try:
                cells = row.select("td")
                if len(cells) < 5:
                    continue

                # Cell[0]: Title + detail link
                link = cells[0].select_one("a")
                if not link:
                    continue
                title = link.get_text(strip=True)
                onclick = link.get("onclick", "") or link.get("href", "")

                # Extract UUID from urlOpen('xxx')
                detail_id = None
                uid_match = re.search(r"urlOpen\('([^']+)'\)", onclick)
                if uid_match:
                    detail_id = uid_match.group(1)

                if not title or len(title) < 5:
                    continue

                # Cell[1]: Industry category
                industry = cells[1].get_text(strip=True) if len(cells) > 1 else ""

                # Cell[2]: Region 【province】 — strip brackets
                region_raw = cells[2].get_text(strip=True) if len(cells) > 2 else ""
                region = re.sub(r"[【】\[\]]", "", region_raw).strip()

                # Cell[3]: Source platform
                platform = cells[3].get_text(strip=True) if len(cells) > 3 else ""

                # Cell[4]: Publish date
                date_str = cells[4].get_text(strip=True) if len(cells) > 4 else ""
                pub_date = None
                try:
                    pub_date = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
                except (ValueError, TypeError):
                    pub_date = date.today()

                # Build detail URL
                detail_url = ""
                if detail_id:
                    detail_url = DETAIL_URL_TMPL.format(uuid=detail_id)

                # Build description from available metadata
                desc_parts = []
                if industry:
                    desc_parts.append(f"行业: {industry}")
                if region:
                    desc_parts.append(f"地区: {region}")
                if platform:
                    desc_parts.append(f"来源平台: {platform}")
                description = "; ".join(desc_parts) if desc_parts else ""

                records.append({
                    "title": title,
                    "source_url": detail_url,
                    "procurement_org": platform,  # Source platform as proxy for org
                    "region": region,
                    "publish_date": pub_date,
                    "procurement_type": industry,
                    "description": description,
                    "full_text_snippet": description,
                    "source": "bulletin",
                })

            except Exception:
                continue

        logger.info("bulletin: parsed %d records from page", len(records))
        return records
