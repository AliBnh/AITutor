"""Explain the 143 vs 122 count discrepancy in Contenu Premium."""
import sys, json, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / 'evidence'

index_html = (EVIDENCE / 'course-index.html').read_bytes()
soup = BeautifulSoup(index_html, 'html.parser')

# Find Premium section
premium_section = None
for h2 in soup.select('h2'):
    if 'Premium' in h2.get_text():
        premium_section = h2.find_parent('div', class_='t')
        break

# Count ALL href=/element/ links vs UNIQUE element IDs
all_links = []
unique_ids = set()
for a in premium_section.select('a[href]'):
    href = a.get('href', '')
    m = re.search(r'/element/(\d+)', href)
    if m:
        eid = m.group(1)
        all_links.append((eid, href, a.get_text(strip=True)))
        unique_ids.add(eid)

print('Total element links in Premium section (including duplicates):', len(all_links))
print('Unique element IDs in Premium section:', len(unique_ids))
print()

# Find duplicates
from collections import Counter
id_counts = Counter(eid for eid, _, _ in all_links)
dupes = [(eid, cnt) for eid, cnt in id_counts.items() if cnt > 1]
print('Element IDs appearing more than once (same resource linked multiple times):')
for eid, cnt in sorted(dupes, key=lambda x: -x[1])[:20]:
    instances = [(href, text) for e, href, text in all_links if e == eid]
    print(f'  element/{eid} appears {cnt}x:')
    for href, text in instances:
        print(f'    href={href!r:60s} text={text!r}')
print()
print('Total duplicate links (same resource linked N times = N-1 extra links):', sum(c-1 for _, c in dupes))
