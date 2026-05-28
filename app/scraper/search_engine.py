"""Free bidding scraper using search engines as discovery mechanism.

Search engines index bidding sites broadly and are less likely to block.
This avoids directly hitting government procurement sites that have aggressive
anti-scraping (ccgp.gov.cn blocks IPs on first request).
"""
import logging
import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from app.scraper.base import BaseScraper
from app.scraper.utils import random_delay

logger = logging.getLogger("scraper.search_engine")

# Bidding-specific domains to look for in search results
BIDDING_DOMAINS = [
    "ccgp.gov.cn",
    "cebpubservice.com",
    "chinabidding.com",
    "bidcenter.com.cn",
    "cftcy.com",
    "zhenweisoft.com",
    "bidding.cn",
    "crecgec.com",
    "ctbpsp.com",
]


class BingSearchScraper(BaseScraper):
    """Use Bing search to discover bidding announcements."""

    name = "bing_search"
    BASE_URL = "https://www.bing.com/search"

    def fetch_today(self):
        today = date.today()
        yesterday = today - timedelta(days=3)  # 3-day window for wider coverage

        all_records = []
        queries = [
            "互联网 招标公告",
            "网络设备 招标",
            "服务器 采购 招标",
            "信息化设备 招标公告",
            "互联网平台 采购 招标",
            "数据中心 招标公告",
            "网络安全设备 招标",
        ]

        for query in queries:
            records = self._search(query, max_pages=2)
            for r in records:
                if r not in all_records:
                    all_records.append(r)
            if len(all_records) >= 50:
                break
            random_delay()

        logger.info("bing_search: fetched %d total records", len(all_records))
        return all_records

    def _search(self, query, max_pages=2):
        records = []
        for page in range(max_pages):
            params = {
                "q": query,
                "first": page * 10 + 1,
                "setlang": "zh-Hans",
                "cc": "cn",
            }
            resp = self._get(self.BASE_URL, params=params)
            if not resp:
                break

            page_records = self.parse_list(resp.text)
            if not page_records:
                break

            records.extend(page_records)
            random_delay()
        return records

    def parse_list(self, html):
        soup = BeautifulSoup(html, "html.parser")
        records = []

        # Bing search result items
        items = soup.select("li.b_algo") or soup.select(".b_algo") or soup.select("li.b_ans")
        if not items:
            items = soup.select("ol#b_results li")

        for item in items:
            try:
                link_el = item.select_one("h2 a") or item.select_one("a")
                if not link_el:
                    continue
                title = link_el.get_text(strip=True)
                href = link_el.get("href", "")
                if not title or not href:
                    continue

                # Only keep results from bidding-related sites
                if not any(d in href for d in BIDDING_DOMAINS):
                    continue

                # Extract snippet
                snippet_el = item.select_one(".b_caption p") or item.select_one(".b_snippet")
                description = snippet_el.get_text(strip=True) if snippet_el else ""

                # Try to extract date from snippet or title
                pub_date = self._extract_date(title + " " + description)

                # Try to extract org/region from snippet
                org = None
                region = None
                org_match = re.search(r'(采购[人单位方]|招标[人单位]|业主)[：:]\s*([^\s，。,\.]+)', description)
                if org_match:
                    org = org_match.group(2)

                records.append({
                    "title": title,
                    "source_url": href,
                    "procurement_org": org,
                    "region": region,
                    "publish_date": pub_date,
                    "description": description,
                    "source": "bing_search",
                })
            except Exception:
                continue
        return records

    def _extract_date(self, text):
        patterns = [
            r'(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?',
            r'(\d{4})(\d{2})(\d{2})',
        ]
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                try:
                    return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                except ValueError:
                    pass
        return date.today()


class BaiduSearchScraper(BaseScraper):
    """Use Baidu search to discover bidding announcements."""

    name = "baidu_search"
    BASE_URL = "https://www.baidu.com/s"

    def fetch_today(self):
        all_records = []
        queries = [
            "互联网 招标公告",
            "网络设备 采购 招标",
            "服务器 交换机 招标",
            "信息化 招标公告",
        ]

        for query in queries:
            records = self._search(query, max_pages=2)
            for r in records:
                if r not in all_records:
                    all_records.append(r)
            if len(all_records) >= 50:
                break
            random_delay()

        logger.info("baidu_search: fetched %d total records", len(all_records))
        return all_records

    def _search(self, query, max_pages=2):
        records = []
        for page in range(max_pages):
            params = {
                "wd": query,
                "pn": page * 10,
                "rn": "10",
            }
            resp = self._get(self.BASE_URL, params=params)
            if not resp:
                break

            page_records = self.parse_list(resp.text)
            if not page_records:
                break

            records.extend(page_records)
            random_delay()
        return records

    def parse_list(self, html):
        soup = BeautifulSoup(html, "html.parser")
        records = []

        # Baidu search result items
        items = soup.select("div.result") or soup.select(".result") or soup.select("div.c-container")

        for item in items:
            try:
                link_el = item.select_one("h3 a") or item.select_one("a")
                if not link_el:
                    continue
                title = link_el.get_text(strip=True)
                href = link_el.get("href", "")
                if not title or not href:
                    continue

                # Only keep results from bidding sites
                if not any(d in href for d in BIDDING_DOMAINS):
                    continue

                # Extract snippet
                snippet_el = item.select_one(".c-abstract") or item.select_one(".content-right_8Zs40")
                description = snippet_el.get_text(strip=True) if snippet_el else ""

                # Extract date
                pub_date = self._extract_date(title + " " + description)
                if not pub_date:
                    pub_date = date.today()

                records.append({
                    "title": title,
                    "source_url": href,
                    "procurement_org": None,
                    "region": None,
                    "publish_date": pub_date,
                    "description": description,
                    "source": "baidu_search",
                })
            except Exception:
                continue
        return records

    def _extract_date(self, text):
        patterns = [
            r'(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?',
            r'(\d{4})(\d{2})(\d{2})',
        ]
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                try:
                    return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                except ValueError:
                    pass
        return None
