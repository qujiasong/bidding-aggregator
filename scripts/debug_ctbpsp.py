import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
})

# ctbpsp.com
print("=== ctbpsp.com ===")
resp = s.get("https://www.ctbpsp.com/search?key=互联网", timeout=15)
resp.encoding = "utf-8"
soup = BeautifulSoup(resp.text, "html.parser")
title = soup.select_one("title")
print(f"Title: {title.get_text() if title else 'N/A'}")
print(f"Links: {len(soup.select('a'))}")
print(f"Scripts: {len(soup.select('script'))}")
text = soup.get_text()
print(f"Has '招标': {'招标' in text}")
print(f"Text length: {len(text)}")
print(f"Text[:800]:\n{text[:800]}")

# qianlima.com
print("\n=== qianlima.com ===")
resp2 = s.get("https://www.qianlima.com/search?q=互联网", timeout=15)
resp2.encoding = "utf-8"
soup2 = BeautifulSoup(resp2.text, "html.parser")
title2 = soup2.select_one("title")
print(f"Title: {title2.get_text() if title2 else 'N/A'}")
print(f"Links: {len(soup2.select('a'))}")
text2 = soup2.get_text()
print(f"Has '招标': {'招标' in text2}")
print(f"Text[:500]:\n{text2[:500]}")

# Try cebpubservice bulletin subdomain
print("\n=== bulletin.cebpubservice.com ===")
try:
    resp3 = s.get("https://bulletin.cebpubservice.com/", timeout=15)
    resp3.encoding = "utf-8"
    soup3 = BeautifulSoup(resp3.text, "html.parser")
    title3 = soup3.select_one("title")
    print(f"Status: {resp3.status_code}")
    print(f"Title: {title3.get_text() if title3 else 'N/A'}")
    print(f"Links: {len(soup3.select('a'))}")
    text3 = soup3.get_text()
    print(f"Has '招标': {'招标' in text3}")
    print(f"Text[:500]:\n{text3[:500]}")
except Exception as e:
    print(f"Error: {e}")
