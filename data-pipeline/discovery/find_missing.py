"""Find the 21 element IDs present in course-index.html but missing from source-map."""
import sys, json, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / 'evidence'
BASE = 'https://www.alloschool.com'
COURSE = BASE + '/course/mathematiques-tronc-commun-sciences-biof'

index_html = (EVIDENCE / 'course-index.html').read_bytes()
soup = BeautifulSoup(index_html, 'html.parser')
source_map = json.loads((ROOT / 'source-map.json').read_text(encoding='utf-8'))

# IDs already in source-map
sm_ids = set()
for s in source_map['sections']:
    for rid in s.get('resource_ids', []):
        # rid is like 'alloschool-element-130068'
        eid = rid.replace('alloschool-element-', '')
        sm_ids.add(eid)

print('source-map has', len(sm_ids), 'unique element IDs')

# All element IDs in the HTML (Premium section specifically)
premium_section = None
for h2 in soup.select('h2'):
    if 'Premium' in h2.get_text():
        premium_section = h2.find_parent('div', class_='t')
        break

if not premium_section:
    print('Could not find Premium section in HTML')
    sys.exit(1)

html_premium_ids = set()
for a in premium_section.select('a[href]'):
    href = a.get('href', '')
    m = re.search(r'/element/(\d+)', href)
    if m:
        html_premium_ids.add(m.group(1))

print('Premium section in HTML has', len(html_premium_ids), 'unique element IDs')

# IDs in source-map Premium section
sm_premium = next((s for s in source_map['sections'] if 'Premium' in s.get('observed_label', '')), None)
sm_premium_ids = set()
if sm_premium:
    for rid in sm_premium.get('resource_ids', []):
        sm_premium_ids.add(rid.replace('alloschool-element-', ''))
print('source-map Premium section has', len(sm_premium_ids), 'element IDs')

# Missing
missing = html_premium_ids - sm_premium_ids
extra = sm_premium_ids - html_premium_ids
print()
print('Element IDs in HTML Premium but NOT in source-map:', len(missing))
for eid in sorted(missing, key=int):
    # Find the link text for context
    a = premium_section.find('a', href=re.compile(f'/element/{eid}'))
    text = a.get_text(strip=True) if a else '?'
    row = a.find_parent('tr') if a else None
    row_label = ''
    if row:
        cells = row.find_all('td')
        if cells:
            row_label = cells[1].get_text(strip=True) if len(cells) > 1 else ''
    print(f'  element/{eid}: link_text={text!r:20s} row_label={row_label!r}')

print()
print('Element IDs in source-map Premium but NOT in HTML:', len(extra))
for eid in sorted(extra, key=lambda x: int(x) if x.isdigit() else 0):
    print(f'  element/{eid}')

# Now check ALL sections globally
all_html_ids = set()
for a in soup.select('a[href]'):
    m = re.search(r'/element/(\d+)', a.get('href', ''))
    if m:
        all_html_ids.add(m.group(1))

print()
print('Total unique element IDs in full HTML:', len(all_html_ids))
print('Total in source-map:', len(sm_ids))
all_missing = all_html_ids - sm_ids
all_extra = sm_ids - all_html_ids
print('In HTML but not source-map (all sections):', len(all_missing))
for eid in sorted(all_missing, key=lambda x: int(x) if x.isdigit() else 0):
    a = soup.find('a', href=re.compile(f'/element/{eid}'))
    text = a.get_text(strip=True) if a else '?'
    print(f'  element/{eid}: {text!r}')
print('In source-map but not HTML:', len(all_extra))
