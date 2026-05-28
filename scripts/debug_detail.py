"""Figure out the detail page URL pattern for bulletin.cebpubservice.com"""
import requests
from bs4 import BeautifulSoup
import re

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
})

# Get the search page with actual data
resp = s.get("https://bulletin.cebpubservice.com/xxfbcmses/search/bulletin.html?searchDate=2026-05-27", timeout=15)
resp.encoding = "utf-8"
soup = BeautifulSoup(resp.text, "html.parser")

# Find the urlOpen function definition
scripts = soup.select("script")
for script in scripts:
    if script.string and "urlOpen" in script.string:
        print("=== urlOpen function ===")
        # Print lines containing urlOpen
        for line in script.string.split("\n"):
            if "urlOpen" in line or ".html" in line or "detail" in line.lower():
                print(f"  {line.strip()}")
        print()

# Look for links with data-* attributes or hidden form values
print("=== Table rows with data ===")
rows = soup.select("table tr")
for i, row in enumerate(rows[:5]):
    cells = row.select("td")
    print(f"\nRow {i}: {len(cells)} cells")
    for j, cell in enumerate(cells):
        text = cell.get_text(strip=True)[:100]
        onclick = cell.select_one("a")
        if onclick:
            href = onclick.get("href", "")
            onclick_attr = onclick.get("onclick", "")
            data_attrs = {k: v for k, v in onclick.attrs.items() if k.startswith("data-")}
            print(f"  Cell[{j}]: text='{text}'")
            print(f"    href='{href}'")
            print(f"    onclick='{onclick_attr}'")
            if data_attrs:
                print(f"    data-attrs={data_attrs}")

# Try to find detail URL by looking at actual page links
print("\n=== All links with detail/content patterns ===")
for a in soup.select("a"):
    href = a.get("href", "")
    onclick = a.get("onclick", "")
    for pattern in ["detail", "bulletin", "content", "xxfb", ".html"]:
        if pattern in href.lower() or pattern in onclick.lower():
            text = a.get_text(strip=True)[:60]
            print(f"  [{text}] href={href[:120]} onclick={onclick[:120]}")
            break

# Look at page source for URL construction patterns
print("\n=== URL patterns in page source ===")
url_patterns = re.findall(r'(https?://[^\s"\'<>;]+bulletin[^\s"\'<>;]*)', resp.text)
for u in url_patterns[:10]:
    print(f"  {u[:150]}")
