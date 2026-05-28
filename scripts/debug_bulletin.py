"""Deep dive into bulletin.cebpubservice.com structure."""
import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
})

# Get homepage and analyze links
resp = s.get("https://bulletin.cebpubservice.com/", timeout=15)
resp.encoding = "utf-8"
soup = BeautifulSoup(resp.text, "html.parser")

print("=== All links on page ===")
links = soup.select("a")
for a in links[:30]:
    href = a.get("href", "")
    text = a.get_text(strip=True)
    if text and href and len(text) > 2:
        print(f"  [{text[:50]}] -> {href[:120]}")

# Look for search form
print("\n=== Forms ===")
for form in soup.select("form"):
    action = form.get("action", "")
    method = form.get("method", "get")
    inputs = [(i.get("name",""), i.get("type","")) for i in form.select("input")]
    print(f"  Action: {action}, Method: {method}")
    print(f"  Inputs: {inputs}")

# Check for specific content sections
print("\n=== Key elements ===")
for tag in ["ul", "ol", "table", "div"]:
    els = soup.select(tag)
    if els:
        print(f"  {tag}: {len(els)}")

# Check for data/API endpoints in scripts
print("\n=== Scripts with URLs ===")
import re
for script in soup.select("script"):
    src = script.get("src", "")
    if src:
        print(f"  src: {src}")
    elif script.string:
        # Find URLs in inline scripts
        urls = re.findall(r'https?://[^\s"\'<>]+', script.string)
        for u in urls[:5]:
            print(f"  inline url: {u}")
