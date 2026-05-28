import logging
from datetime import date, timedelta

from bs4 import BeautifulSoup

from app.scraper.base import BaseScraper
from app.scraper.utils import random_delay

logger = logging.getLogger("scraper.ccgp")

# Known region codes used by ccgp search
REGION_CODES = [
    "",      # All regions
    "110000", "120000", "130000", "140000", "150000",  # 北京 天津 河北 山西 内蒙古
    "210000", "220000", "230000",  # 辽宁 吉林 黑龙江
    "310000", "320000", "330000", "340000", "350000", "360000", "370000",  # 上海 江苏 浙江 安徽 福建 江西 山东
    "410000", "420000", "430000", "440000", "450000", "460000",  # 河南 湖北 湖南 广东 广西 海南
    "500000", "510000", "520000", "530000", "540000",  # 重庆 四川 贵州 云南 西藏
    "610000", "620000", "630000", "640000", "650000",  # 陕西 甘肃 青海 宁夏 新疆
]

SEARCH_URL = "http://search.ccgp.gov.cn/bxsearch"


class CCGPScraper(BaseScraper):
    name = "ccgp"

    def fetch_today(self):
        today = date.today()
        start_str = today.strftime("%Y:%m:%d")
        end_str = today.strftime("%Y:%m:%d")

        all_records = []
        # Search with multiple keywords to broaden coverage
        keywords = ["互联网", "网络设备", "服务器", "交换机", "信息化"]

        for kw in keywords:
            records = self._search_keyword(kw, start_str, end_str)
            for r in records:
                if r not in all_records:
                    all_records.append(r)
            random_delay()

        logger.info("ccgp: fetched %d total records across %d keywords", len(all_records), len(keywords))
        return all_records

    def _search_keyword(self, keyword, start_time, end_time, max_pages=3):
        records = []
        for page in range(1, max_pages + 1):
            data = {
                "searchtype": "1",
                "page_index": str(page),
                "bidSort": "0",
                "buyerName": "",
                "projectId": "",
                "pinMu": "0",
                "bidType": "0",
                "dbselect": "bidx",
                "kw": keyword,
                "start_time": start_time,
                "end_time": end_time,
                "timeType": "6",
                "zone": "",
            }
            resp = self._post(SEARCH_URL, data=data)
            if not resp:
                logger.warning("ccgp: no response for keyword=%s page=%d", keyword, page)
                break

            if self.has_captcha(resp.text):
                logger.warning("ccgp: captcha detected for keyword=%s page=%d", keyword, page)
                break

            page_records = self.parse_list(resp.text)
            if not page_records:
                break

            records.extend(page_records)
            logger.info("ccgp: keyword=%s page=%d got %d records", keyword, page, len(page_records))
            random_delay()

        return records

    def parse_list(self, html):
        soup = BeautifulSoup(html, "html.parser")
        records = []
        # ccgp search results are in a table with class containing "table"
        rows = soup.select("table tbody tr") or soup.select("table tr") or soup.select("ul.vsc-ul li")
        if not rows:
            rows = soup.select("li") or soup.select("div.result-item")

        for row in rows:
            try:
                link = row.select_one("a")
                if not link:
                    continue
                title = link.get_text(strip=True)
                href = link.get("href", "")
                if not title or not href:
                    continue

                # Normalize href
                if href.startswith("/"):
                    href = "http://www.ccgp.gov.cn" + href
                elif not href.startswith("http"):
                    href = "http://search.ccgp.gov.cn/" + href

                # Try to extract date and org from sibling cells
                cells = row.select("td")
                region = None
                org = None
                pub_date = None
                if len(cells) >= 3:
                    org = cells[1].get_text(strip=True) if len(cells) > 1 else None
                    region = cells[2].get_text(strip=True) if len(cells) > 2 else None
                if len(cells) >= 4:
                    pub_date_str = cells[-1].get_text(strip=True) if cells else None
                    if pub_date_str:
                        try:
                            pub_date = date.fromisoformat(pub_date_str.replace(".", "-"))
                        except (ValueError, TypeError):
                            pass

                records.append({
                    "title": title,
                    "source_url": href,
                    "procurement_org": org,
                    "region": region,
                    "publish_date": pub_date,
                    "source": "ccgp",
                })
            except Exception:
                continue
        return records


class CEBPScraper(BaseScraper):
    name = "cebpubservice"

    SEARCH_URL = "https://www.cebpubservice.com"

    def fetch_today(self):
        today = date.today()
        records = []

        keywords = ["互联网", "网络设备", "服务器", "信息化"]
        for kw in keywords:
            kw_records = self._search_keyword(kw, today)
            for r in kw_records:
                if r not in records:
                    records.append(r)
            if len(records) >= 30:
                break
            random_delay()

        logger.info("cebpubservice: fetched %d total records", len(records))
        return records

    def _search_keyword(self, keyword, target_date, max_pages=3):
        records = []
        for page in range(1, max_pages + 1):
            params = {
                "keywords": keyword,
                "page": str(page),
                "type": "招标公告",
            }
            resp = self._get(self.SEARCH_URL, params=params)
            if not resp:
                break
            if self.has_captcha(resp.text):
                logger.warning("cebpubservice: captcha detected")
                break
            page_records = self.parse_list(resp.text, target_date)
            if not page_records:
                break
            records.extend(page_records)
            random_delay()
        return records

    def parse_list(self, html, target_date=None):
        soup = BeautifulSoup(html, "html.parser")
        records = []

        # Try common result list patterns
        items = (
            soup.select(".result-item") or
            soup.select(".list-item") or
            soup.select("ul.list li") or
            soup.select(".news-list li") or
            soup.select("a[href*='detail']")
        )

        for item in items:
            try:
                link = item if item.name == "a" else item.select_one("a")
                if not link:
                    continue
                title = link.get_text(strip=True)
                href = link.get("href", "")
                if not title or len(title) < 5:
                    continue

                if href.startswith("/"):
                    href = "https://www.cebpubservice.com" + href
                elif not href.startswith("http"):
                    continue

                # Try to get date text
                date_el = item.select_one(".date, .time, span.time")
                pub_date = target_date
                if date_el:
                    date_str = date_el.get_text(strip=True)
                    try:
                        pub_date = date.fromisoformat(date_str.replace(".", "-"))
                    except (ValueError, TypeError):
                        pass

                records.append({
                    "title": title,
                    "source_url": href,
                    "procurement_org": None,
                    "region": None,
                    "publish_date": pub_date,
                    "source": "cebpubservice",
                })
            except Exception:
                continue
        return records
