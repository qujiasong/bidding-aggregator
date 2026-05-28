import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
})

# Test Bing
print("=== BING ===")
params = {"q": "互联网 招标公告", "first": 1, "setlang": "zh-Hans", "cc": "cn"}
resp = s.get("https://www.bing.com/search", params=params, timeout=15)
print(f"Status: {resp.status_code}, Length: {len(resp.text)}")

soup = BeautifulSoup(resp.text, "html.parser")
print(f"Title: {soup.select_one('title').get_text(strip=True) if soup.select_one('title') else 'N/A'}")

# Check all class patterns
for pat in ["b_algo", "b_ans", "b_results", "b_caption"]:
    els = soup.select(f"[class*={pat}]")
    print(f"  [{pat}]: {len(els)} elements")

# Check ol/li structure
print(f"  ol: {len(soup.select('ol'))}")
print(f"  li: {len(soup.select('li'))}")

# Find all links with href containing bidding domains
bidding_links = 0
for a in soup.select("a"):
    href = a.get("href", "")
    if any(d in href for d in ["ccgp", "cebpubservice", "bidding", "chinabidding"]):
        bidding_links += 1
        print(f"  BIDDING LINK: {a.get_text(strip=True)[:80]} -> {href[:100]}")

print(f"Total bidding-related links: {bidding_links}")

# Check page text for key indicators
text = soup.get_text()
if "招标" in text:
    print("PASS: contains '招标'")
else:
    print("FAIL: does not contain '招标'")

# Print first 1000 chars
print(f"\nText snippet:\n{text[:800]}")
