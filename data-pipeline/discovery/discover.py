"""Bounded source discovery, not bulk acquisition or production ingestion.

Run inventory offline from the saved index. Probe explicitly selected URLs only.
Network evidence is cached; each request waits at least robots Crawl-delay.
"""
import hashlib
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
BASE = 'https://www.alloschool.com'
COURSE = BASE + '/course/mathematiques-tronc-commun-sciences-biof'
UA = 'AITutorDiscovery/0.1 (educational source inventory; no bulk downloads)'

def now():
    return datetime.now(timezone.utc).isoformat()

def save(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def inventory():
    raw = (ROOT / 'evidence/course-index.html').read_bytes()
    soup = BeautifulSoup(raw, 'html.parser')
    sections = []
    resources = {}
    chapter = 0
    for heading in soup.select('h2'):
        box = heading.find_parent('div', class_='t')
        if not box:
            continue
        label = heading.get_text(' ', strip=True)
        section_link = box.select_one('a[href*="/section/"]')
        is_chapter = label not in ['Le programme pédagogique', 'Contenu Premium (Maths TC)', 'Révision du programme de Maths 3AC', 'Devoirs 1er semestre', 'Devoirs 2nd semestre']
        if is_chapter:
            chapter += 1
        cid = chapter if is_chapter else None
        section = {'observed_label': label, 'section_url': section_link['href'] if section_link else None, 'chapter_id': cid, 'semester': (1 if cid <= 9 else 2) if cid else None, 'resource_ids': []}
        group = None
        for a in box.select('div.t-b a[href]'):
            href = urljoin(COURSE, a['href'])
            if not re.search(r'/element/\d+', href):
                if a.find_parent('li', class_='accordeon-head'):
                    group = a.get_text(' ', strip=True)
                continue
            eid = re.search(r'/element/(\d+)', href).group(1)
            rid = 'alloschool-element-' + eid
            title = a.get_text(' ', strip=True)
            row = a.find_parent('tr')
            cells = row.find_all('td', recursive=False) if row else []
            chapter_ids = [cid] if cid else []
            row_label = None
            if label == 'Contenu Premium (Maths TC)' and len(cells) == 5:
                row_label = ' | '.join(c.get_text(' ', strip=True) for c in cells[:3])
            elif label == 'Contenu Premium (Maths TC)' and len(cells) == 4:
                row_label = cells[1].get_text(' ', strip=True)
                if cells[0].get_text(strip=True).isdigit():
                    chapter_ids = [int(cells[0].get_text(strip=True))]
            icons = ' '.join(c for span in a.select('span') for c in span.get('class', []))
            kind = 'pdf_document' if 'file-pdf' in icons else ('youtube_video' if 'youtube' in icons else ('document' if title in ['Doc', 'PDF'] else 'premium_video'))
            if rid not in resources:
                resources[rid] = {'resource_id': rid, 'source_url': BASE + '/element/' + eid, 'observed_urls': [], 'title': (row_label + ' — ' + title) if row_label else title, 'chapter_ids': [], 'resource_type': kind, 'language': 'unverified', 'access_status': 'discovered_not_checked', 'content_type': None, 'resolved_url': None, 'discovered_at': now(), 'checked_at': None, 'download_status': 'not_downloaded', 'content_hash': None, 'destination': None, 'occurrences': [], 'correction_candidates': []}
            item = resources[rid]
            if href not in item['observed_urls']:
                item['observed_urls'].append(href)
            item['chapter_ids'] = sorted(set(item['chapter_ids'] + chapter_ids))
            item['occurrences'].append({'parent_page': COURSE, 'section_url': section['section_url'], 'section_label': label, 'group': group, 'link_text': title, 'row_label': row_label, 'advertised_free_video': '*' in title if kind == 'premium_video' else None})
            if rid not in section['resource_ids']:
                section['resource_ids'].append(rid)
        sections.append(section)
    for item in resources.values():
        title = item['title']
        counterpart = title.replace('Corrigé série', 'Série') if 'Corrigé série' in title else None
        if counterpart:
            for other in resources.values():
                if other['title'].casefold() == counterpart.casefold():
                    item['correction_candidates'].append({'resource_id': other['resource_id'], 'relationship': 'correction_of', 'status': 'title_match_not_content_verified'})
                    other['correction_candidates'].append({'resource_id': item['resource_id'], 'relationship': 'corrected_by', 'status': 'title_match_not_content_verified'})
    save('source-map.json', {'schema_version': 'discovery-0.1', 'course_url': COURSE, 'index_sha256': hashlib.sha256(raw).hexdigest(), 'observed_at': now(), 'scope': 'TC Sciences BIOF course and linked supporting resources; not unrelated whole-site content', 'sections': sections, 'navigation_links': [{'label': a.get_text(' ', strip=True), 'url': a['href']} for a in soup.select('a[href]') if '/category/' in a['href'] or '/publication/' in a['href']]})
    (ROOT / 'resource-manifest.jsonl').write_text(''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in resources.values()), encoding='utf-8')
    print(json.dumps({'sections': len(sections), 'chapters': chapter, 'unique_resources': len(resources), 'types': Counter(x['resource_type'] for x in resources.values()), 'section_counts': [(s['observed_label'], len(s['resource_ids'])) for s in sections]}, ensure_ascii=False, indent=2))

def probe(urls):
    directory = ROOT / 'evidence'
    directory.mkdir(exist_ok=True)
    session = requests.Session()
    session.headers['User-Agent'] = UA
    # Reuse robots evidence if captured; unknown policy must not silently permit fetching.
    robots_path = directory / 'robots.txt'
    if not robots_path.exists():
        r = session.get(BASE + '/robots.txt', timeout=40)
        r.raise_for_status()
        robots_path.write_bytes(r.content)
        time.sleep(10)
    robots = RobotFileParser()
    robots.parse(robots_path.read_text().splitlines())
    delay = max(10, robots.crawl_delay(UA) or 0)
    last = 0.0
    for url in urls:
        key = hashlib.sha256(url.encode()).hexdigest()[:20]
        meta_file = directory / (key + '.json')
        if meta_file.exists():
            print('CACHED', url, flush=True)
            continue
        meta = {'requested_url': url, 'checked_at': now(), 'redirect_chain': []}
        try:
            current = url
            for hop in range(8):
                parsed = urlparse(current)
                if parsed.hostname not in ['www.alloschool.com', 'alloschool.com']:
                    raise ValueError('External redirect recorded, not fetched: ' + current)
                if not robots.can_fetch(UA, current):
                    raise ValueError('robots_disallowed')
                time.sleep(max(0, delay - (time.monotonic() - last)))
                last = time.monotonic()
                response = session.get(current, timeout=40, allow_redirects=False)
                meta['redirect_chain'].append({'url': current, 'status': response.status_code, 'location': response.headers.get('Location')})
                if response.is_redirect:
                    current = urljoin(current, response.headers['Location'])
                    continue
                break
            else:
                raise ValueError('redirect_limit')
            meta.update({'resolved_url': current, 'status': response.status_code, 'content_type': response.headers.get('Content-Type'), 'bytes': len(response.content), 'sha256': hashlib.sha256(response.content).hexdigest()})
            ext = '.pdf' if response.content.startswith(b'%PDF') else '.html'
            path = directory / (key + ext)
            path.write_bytes(response.content)
            meta['evidence_file'] = str(path.relative_to(ROOT))
            if ext == '.html':
                soup = BeautifulSoup(response.content, 'html.parser')
                meta['title'] = soup.title.get_text(' ', strip=True) if soup.title else None
                meta['headings'] = [x.get_text(' ', strip=True) for x in soup.select('h1,h2,h3,h4')]
                meta['links'] = [{'text': a.get_text(' ', strip=True), 'url': urljoin(current, a['href'])} for a in soup.select('a[href]') if not a['href'].startswith(('#', 'javascript:'))]
                meta['embeds'] = [{'tag': x.name, 'src': x.get('src') or x.get('data')} for x in soup.select('iframe,embed,object')]
                meta['math'] = {'mathml': len(soup.select('math')), 'mathjax_scripts': len(soup.select('script[type^="math/"]')), 'text_latex_delimiters': soup.get_text().count('\\(')}
                text = soup.get_text(' ', strip=True)
                meta['text_excerpt'] = text[:1800]
                (directory / (key + '.txt')).write_text(soup.get_text('\n', strip=True), encoding='utf-8')
            else:
                import fitz
                doc = fitz.open(stream=response.content, filetype='pdf')
                meta['pdf_pages'] = len(doc)
                meta['page_text_chars'] = [len(p.get_text()) for p in doc]
                meta['page_image_counts'] = [len(p.get_images()) for p in doc]
                (directory / (key + '.txt')).write_text('\n'.join(f'PAGE {i+1}\n{p.get_text()}' for i,p in enumerate(doc)), encoding='utf-8')
            if response.status_code in [429, 503]:
                meta['retry_policy'] = 'stop_batch; retry only after Retry-After/backoff'
                save(str(meta_file.relative_to(ROOT)), meta)
                print('STOP', response.status_code, url, flush=True)
                return
        except Exception as exc:
            meta['error'] = str(exc)
        save(str(meta_file.relative_to(ROOT)), meta)
        print(meta.get('status', 'ERROR'), url, meta.get('title') or meta.get('pdf_pages') or meta.get('error'), flush=True)

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:] == ['inventory']:
        inventory()
    elif len(sys.argv) == 3 and sys.argv[1] == 'probe':
        probe(json.loads((ROOT / sys.argv[2]).read_text(encoding='utf-8')))
    else:
        raise SystemExit('Usage: discover.py inventory | probe URL_LIST.json')
