"""Check whether the course index was complete or whether section pages have more resources."""
import sys, json, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / 'evidence'

index_html = (EVIDENCE / 'course-index.html').read_bytes()
soup = BeautifulSoup(index_html, 'html.parser')

print('course-index.html size:', (EVIDENCE / 'course-index.html').stat().st_size, 'bytes')

# Check pagination clues
text = soup.get_text()
clues = ['load more', 'voir plus', 'page suivante', 'next page', 'pagination',
         'infinite', 'lazy', 'ajax', 'offset', 'per_page']
found = [c for c in clues if c.lower() in text.lower()]
print('Pagination/lazy-load clues:', found)

# Count section boxes and their element counts
section_boxes = soup.select('h2')
print('\nSection headers and their element counts in course-index.html:')
for h in section_boxes:
    parent = h.find_parent('div', class_='t')
    if parent:
        links = parent.select('a[href*="/element/"]')
        label = h.get_text(strip=True)[:45]
        print('  ' + str(len(links)).rjust(3) + '  ' + label)

# Compare with source-map section counts
source_map = json.loads((ROOT / 'source-map.json').read_text(encoding='utf-8'))
print()
print('source-map.json section resource counts:')
for s in source_map['sections']:
    n = len(s.get('resource_ids', []))
    print('  ' + str(n).rjust(3) + '  ' + s['observed_label'][:45])

# The critical check: are all sections fully expanded in the index HTML,
# or do section pages (/section/NNNN) have MORE resources?
# If course-index resource count == sum of all section counts, it was complete.
resources = [json.loads(l) for l in (ROOT/'resource-manifest.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
print()
print('Total resources in manifest:', len(resources))

# Any resource_ids in source-map NOT in manifest?
manifest_ids = {r['resource_id'] for r in resources}
all_sm_ids = set()
for s in source_map['sections']:
    all_sm_ids.update(s.get('resource_ids', []))
missing_from_manifest = all_sm_ids - manifest_ids
extra_in_manifest = manifest_ids - all_sm_ids
print('source-map resource IDs not in manifest:', len(missing_from_manifest))
print('manifest IDs not in any source-map section:', len(extra_in_manifest))
