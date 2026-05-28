import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
})

data = {
    "searchtype": "1",
    "page_index": "1",
    "bidSort": "0",
    "dbselect": "bidx",
    "kw": "互联网",
    "start_time": "2026:05:27",
    "end_time": "2026:05:27",
    "timeType": "6",
}

print("=== Testing ccgp.gov.cn ===")
resp = s.post("http://search.ccgp.gov.cn/bxsearch", data=data, timeout=30)
print(f"Status: {resp.status_code}, Length: {len(resp.text)}")

soup = BeautifulSoup(resp.text, "html.parser")
links = soup.select("a")
print(f"Links found: {len(links)}")
for a in links[:10]:
    print(f"  {a.get_text(strip=True)[:60]} -> {a.get('href', '')[:80]}")

print("\nTables:", len(soup.select("table")))
print("ULs:", len(soup.select("ul")))
print("LIs:", len(soup.select("li")))

# Check for common result patterns
for cls in ["result", "list", "item", "vsc", "search"]:
    els = soup.select(f"[class*={cls}]")
    if els:
        print(f"Elements with '{cls}' in class: {len(els)}")

# Print page title
title = soup.select_one("title")
if title:
    print(f"\nPage title: {title.get_text(strip=True)}")

# Text snippet
text = soup.get_text()[:600]
print(f"\nText snippet:\n{text}")
