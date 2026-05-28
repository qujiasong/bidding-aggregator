"""Inspect all 6 cells of each table row on bulletin page"""
import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
})

resp = s.get(
    "https://bulletin.cebpubservice.com/xxfbcmses/search/bulletin.html?searchDate=2026-05-27",
    timeout=15
)
resp.encoding = "utf-8"
soup = BeautifulSoup(resp.text, "html.parser")

rows = soup.select("table tr")
print(f"Total rows: {len(rows)}")

for i, row in enumerate(rows[1:16]):  # Skip header row, show 15 rows
    cells = row.select("td")
    if len(cells) < 2:
        continue
    print(f"\n=== Row {i} ===")
    for j, cell in enumerate(cells):
        text = cell.get_text(strip=True)
        # Check for links
        links = cell.select("a")
        link_info = ""
        if links:
            for a in links:
                onclick = a.get("onclick", "") or a.get("href", "")
                link_info = f" [onclick={onclick[:80]}]"
        print(f"  Cell[{j}]: {text[:120]}{link_info}")
