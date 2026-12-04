"""
Probe actual section sub-pages to verify they don't contain MORE resources
than what the course index exposed. Uses cached robots.txt + 10s delay.
Only fetches the 20 section pages, not individual resources.
"""
import hashlib, json, re, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from pathlib import Path
from urllib.robotparser import RobotFileParser
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / 'evidence'
UA = 'AITutorDiscovery/0.1 (educational source inventory; no bulk downloads)'
CRAWL_DELAY = 10

robots = RobotFileParser()
robots.parse((EVIDENCE / 'robots.txt').read_text(encoding='utf-8').splitlines())

session = requests.Session()
session.headers['User-Agent'] = UA

source_map = json.loads((ROOT / 'source-map.json').read_text(encoding='utf-8'))
manifest_ids = set()
resources = [json.loads(l) for l in (ROOT/'resource-manifest.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
for r in resources:
    eid = r['resource_id'].replace('alloschool-element-', '')
    manifest_ids.add(eid)

last_t = [0.0]
results = []

for s in source_map['sections']:
    section_url = s.get('section_url')
    if not section_url:
        continue
    if not robots.can_fetch(UA, section_url):
        print(f'ROBOTS_SKIP {section_url}')
        continue
    
    key = hashlib.sha256(section_url.encode()).hexdigest()[:20]
    cache_path = EVIDENCE / f'section_{key}.json'
    
    if cache_path.exists():
        cached = json.loads(cache_path.read_text(encoding='utf-8'))
        ids_on_page = set(cached.get('element_ids', []))
        new_ids = ids_on_page - manifest_ids
        print(f'CACHED  {len(ids_on_page):3d} elements | {len(new_ids):3d} NEW | {s["observed_label"][:40]}')
        results.append({'section': s['observed_label'], 'on_page': len(ids_on_page), 'new': len(new_ids), 'new_ids': list(new_ids)})
        continue
    
    elapsed = time.monotonic() - last_t[0]
    if elapsed < CRAWL_DELAY:
        time.sleep(CRAWL_DELAY - elapsed)
    last_t[0] = time.monotonic()
    
    try:
        resp = session.get(section_url, timeout=45)
        status = resp.status_code
        
        if status == 200:
            page_soup = BeautifulSoup(resp.content, 'html.parser')
            ids_on_page = set()
            for a in page_soup.select('a[href]'):
                m = re.search(r'/element/(\d+)', a.get('href', ''))
                if m:
                    ids_on_page.add(m.group(1))
            
            new_ids = ids_on_page - manifest_ids
            meta = {
                'section_url': section_url,
                'label': s['observed_label'],
                'status': status,
                'element_ids': list(ids_on_page),
                'new_ids': list(new_ids),
            }
            cache_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
            
            status_str = 'NEW!' if new_ids else 'OK  '
            print(f'{status_str}  {len(ids_on_page):3d} elements | {len(new_ids):3d} NEW | {s["observed_label"][:40]}')
            if new_ids:
                for eid in sorted(new_ids, key=lambda x: int(x) if x.isdigit() else 0):
                    a = page_soup.find('a', href=re.compile(f'/element/{eid}'))
                    text = a.get_text(strip=True) if a else '?'
                    print(f'       NEW element/{eid}: {text!r}')
            results.append({'section': s['observed_label'], 'on_page': len(ids_on_page), 'new': len(new_ids), 'new_ids': list(new_ids)})
        else:
            print(f'HTTP{status} {section_url}')
            results.append({'section': s['observed_label'], 'on_page': 0, 'new': 0, 'error': f'http_{status}'})
            
    except Exception as e:
        print(f'ERROR {section_url}: {e}')
        results.append({'section': s['observed_label'], 'on_page': 0, 'new': 0, 'error': str(e)})

total_new = sum(r['new'] for r in results)
print()
print(f'=== SUMMARY: {total_new} new element IDs found across all section pages ===')
if total_new == 0:
    print('Course index was COMPLETE — no resources hidden in section sub-pages.')
else:
    print('INCOMPLETE — section pages have resources not in the course index.')
    all_new = []
    for r in results:
        all_new.extend(r.get('new_ids', []))
    (ROOT / 'missing_element_ids.json').write_text(json.dumps(sorted(all_new, key=lambda x: int(x) if x.isdigit() else 0), ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Saved missing_element_ids.json with {len(all_new)} IDs to probe.')
