"""Test various free bidding data sources for accessibility."""
import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
})

sources = [
    ("ccgp 采购公告列表", "http://www.ccgp.gov.cn/cggg/"),
    ("ccgp 招标公告", "http://www.ccgp.gov.cn/cggg/zygg/"),
    ("chinabidding 搜索", "https://www.chinabidding.com/search/index.htm?keywords=互联网"),
    ("ctbpsp 搜索", "https://www.ctbpsp.com/search?key=互联网"),
    ("中国招标投标协会", "http://www.ctba.org.cn/list_2296.html"),
    ("千里马招标网", "https://www.qianlima.com/search?q=互联网"),
]

for name, url in sources:
    try:
        resp = s.get(url, timeout=15, allow_redirects=True)
        soup = BeautifulSoup(resp.text, "html.parser")
        title = soup.select_one("title")
        title_text = title.get_text(strip=True) if title else "N/A"
        links = len(soup.select("a"))
        has_procurement = "采购" in resp.text or "招标" in resp.text or "公告" in resp.text
        print(f"[{resp.status_code}] {name}")
        print(f"  Title: {title_text[:80]}")
        print(f"  Links: {links}, Has bidding keywords: {has_procurement}")
        print(f"  Length: {len(resp.text)}")
    except Exception as e:
        print(f"[FAIL] {name}: {e}")
    print()
