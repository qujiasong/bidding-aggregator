import time
import logging
from abc import ABC, abstractmethod
from datetime import date

import requests
from bs4 import BeautifulSoup

from app.scraper.utils import random_ua, random_delay

logger = logging.getLogger("scraper")


class BaseScraper(ABC):
    name = "base"
    timeout = 30
    max_retries = 3

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        })
        # Initialize with a first UA; each _get/_post call rotates it
        self.session.headers["User-Agent"] = random_ua()

    def _get(self, url, params=None, referer=None):
        for attempt in range(self.max_retries):
            try:
                self.session.headers["User-Agent"] = random_ua()
                if referer:
                    self.session.headers["Referer"] = referer
                resp = self.session.get(url, params=params, timeout=self.timeout)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding or "utf-8"
                return resp
            except requests.RequestException as e:
                logger.warning("%s: attempt %d/%d failed: %s", self.name, attempt + 1, self.max_retries, e)
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
        return None

    def _post(self, url, data=None, referer=None):
        for attempt in range(self.max_retries):
            try:
                self.session.headers["User-Agent"] = random_ua()
                if referer:
                    self.session.headers["Referer"] = referer
                resp = self.session.post(url, data=data, timeout=self.timeout)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding or "utf-8"
                return resp
            except requests.RequestException as e:
                logger.warning("%s: attempt %d/%d failed: %s", self.name, attempt + 1, self.max_retries, e)
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
        return None

    def has_captcha(self, html):
        if not html:
            return True
        markers = ["验证码", "captcha", "请输入验证码", "verifyCode", "滑动验证"]
        lower = html.lower()
        return any(m.lower() in lower for m in markers)

    @abstractmethod
    def fetch_today(self):
        ...

    @abstractmethod
    def parse_list(self, html):
        ...

    def run(self):
        start = time.time()
        result = {
            "source": self.name,
            "status": "failed",
            "records": [],
            "error": None,
            "duration": 0,
        }
        try:
            records = self.fetch_today()
            result["records"] = records
            result["status"] = "success" if records else "partial"
        except Exception as e:
            logger.exception("%s: scrape error", self.name)
            result["error"] = str(e)
            result["status"] = "failed"
        result["duration"] = round(time.time() - start, 2)
        logger.info("%s: status=%s count=%d duration=%.1fs",
                     self.name, result["status"], len(result["records"]), result["duration"])
        return result
