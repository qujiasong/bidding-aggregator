"""Test the bulletin.cebpubservice.com search API endpoints."""
import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://bulletin.cebpubservice.com/",
})

base = "https://bulletin.cebpubservice.com/xxfbcmses/search"

endpoints = [
    ("招标公告", f"{base}/bulletin.html?searchDate=2026-05-27"),
    ("结果公告", f"{base}/result.html?searchDate=2026-05-27"),
    ("候选人公示", f"{base}/candidate.html?searchDate=2026-05-27"),
]

for name, url in endpoints:
    try:
        resp = s.get(url, timeout=15)
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")
        print(f"\n=== {name} ===")
        print(f"Status: {resp.status_code}, Length: {len(resp.text)}")

        # Check for result items
        trs = soup.select("table tr") or soup.select("li")
        links = soup.select("a")
        print(f"TR elements: {len(soup.select('tr'))}")
        print(f"Links: {len(links)}")

        # Show actual links with text
        bidding_links = 0
        for a in links:
            text = a.get_text(strip=True)
            href = a.get("href", "")
            if len(text) > 10 and href:
                print(f"  [{text[:80]}] -> {href[:120]}")
                bidding_links += 1
                if bidding_links >= 10:
                    break

        # If no links found, show page title and text
        if bidding_links == 0:
            title = soup.select_one("title")
            print(f"  Title: {title.get_text() if title else 'N/A'}")
            print(f"  Text[:500]: {soup.get_text()[:500]}")

    except Exception as e:
        print(f"\n=== {name} ===")
        print(f"Error: {e}")
