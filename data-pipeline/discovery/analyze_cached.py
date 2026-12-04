"""Offline evidence analysis; never makes network requests."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent

def write(name, obj):
    (ROOT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

def content_kind(title):
    t = title.casefold()
    for needle, kind in [('lexique','glossary'), ('symboles','notation_reference'), ('corrigé devoir','test_correction'), ('devoir','test_paper'), ('non corrig','uncorrected_exercises'), ('corrigé série','series_correction'), ('série','exercise_series'), ('cours et exercices','mixed_course_exercises'), ('exercices corrig','corrected_exercises'), ('résumé','summary'), ('méthode','method_sheet'), ('bilan','prerequisite_revision'), ('cours','course')]:
        if needle in t:
            return kind
    return 'unclassified'

def main():
    resources = [json.loads(line) for line in (ROOT/'resource-manifest.jsonl').read_text(encoding='utf-8').splitlines()]
    evidence = [json.loads(p.read_text(encoding='utf-8')) for p in (ROOT/'evidence').glob('*.json')]
    by_url = {m['requested_url']: m for m in evidence}
    html_profiles, assets, samples = [], {}, []
    for m in evidence:
        if not m.get('evidence_file'):
            continue
        if m['evidence_file'].endswith('.pdf'):
            samples.append({k:v for k,v in m.items() if k not in ['links','text_excerpt']})
            continue
        soup = BeautifulSoup((ROOT/m['evidence_file']).read_bytes(), 'html.parser')
        main = soup.select_one('.sld-marker')
        if main:
            profile = {'url': m['requested_url'], 'title': m['title'], 'slides': len(main.select('.slde-content')), 'mathml_count': len(main.select('math')), 'mathml_tags': dict(Counter(t.name for math in main.select('math') for t in math.find_all())), 'tables': len(main.select('table')), 'images': [], 'outline': [h.get_text(' ',strip=True) for h in main.select('h2,h3,h4')], 'solution_heading_count': sum(bool(re.search(r'corrig|solution|correction',h.get_text(),re.I)) for h in main.select('h2,h3,h4'))}
            for img in main.select('img[src]'):
                url = urljoin(m['resolved_url'],img['src'])
                if url.startswith('data:'):
                    continue
                profile['images'].append(url)
                asset = assets.setdefault(url, {'asset_id': 'asset-'+hashlib.sha256(url.encode()).hexdigest()[:20], 'source_url':url, 'parent_urls':[], 'role':'figure_or_branding_to_review', 'access_status':'discovered_not_fetched', 'alt':img.get('alt')})
                asset['parent_urls'].append(m['requested_url'])
            html_profiles.append(profile)
            # Preserve MathML and block order without claiming conversion/publication.
            out = ROOT/'samples'/m['requested_url'].rsplit('/',1)[-1]
            out.mkdir(parents=True,exist_ok=True)
            blocks=[]
            for i,slide in enumerate(main.select('.slde-content'),1):
                blocks.append({'slide':i,'source_html':str(slide),'mathml':[str(x) for x in slide.select('math')], 'images':[urljoin(m['resolved_url'],x['src']) for x in slide.select('img[src]')], 'validation_status':'raw_structural_extraction_only'})
            (out/'blocks.json').write_text(json.dumps(blocks,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in resources:
        r['content_category'] = content_kind(r['title'])
        r['language_evidence'] = 'title/section only; content language not yet verified'
        r['language'] = 'ar-fr' if 'Lexique' in r['title'] else 'unverified'
        m = by_url.get(r['source_url'])
        if not m:
            continue
        r.update({'checked_at':m['checked_at'],'resolved_url':m.get('resolved_url'),'content_type':m.get('content_type'),'http_status':m.get('status'),'redirect_chain':m.get('redirect_chain'),'evidence_file':m.get('evidence_file')})
        r['access_status'] = 'landing_http_200' if m.get('status')==200 else 'landing_error'
        r['landing_sha256'] = m.get('sha256')
        r['download_links'] = [x['url'] for x in m.get('links',[]) if re.search(r'\.pdf(?:$|\?)|/pdf(?:$|\?)',x['url'])]
        r['embeds'] = m.get('embeds',[])
        for url in r['download_links']:
            doc = by_url.get(url)
            if doc and doc.get('pdf_pages'):
                r.update({'download_status':'representative_sample_saved','content_hash':doc['sha256'],'destination':doc['evidence_file'],'download_resolved_url':doc['resolved_url']})
        h = next((x for x in html_profiles if x['url']==r['source_url']),None)
        if h:
            r['resource_type'] = 'html_mathml_document'
            r['content_category'] = 'mixed_course_exercises' if r['chapter_ids'] else r['content_category']
            r['extraction_profile'] = {'slides':h['slides'],'mathml_count':h['mathml_count'],'images':len(h['images'])}
            r['download_status'] = 'landing_html_saved'
            r['content_hash'] = m['sha256']
            r['destination'] = m['evidence_file']
    # Candidate correction pairs for tests must be scoped to their source section.
    for r in resources:
        match = re.match(r'Corrigé devoir (\d+)$',r['title'],re.I)
        if match:
            for other in resources:
                if re.match(r'Devoir '+match.group(1)+r' \(',other['title'],re.I) and r['occurrences'][0]['section_url']==other['occurrences'][0]['section_url']:
                    relation={'resource_id':other['resource_id'],'relationship':'correction_of','status':'title_match_not_content_verified'}
                    if relation not in r['correction_candidates']:r['correction_candidates'].append(relation)
    (ROOT/'resource-manifest.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in resources),encoding='utf-8')
    write('html-profiles.json',html_profiles)
    write('asset-manifest.json',list(assets.values()))
    write('sample-results.json',samples)
    write('coverage.json',{'unique_resources':len(resources),'resource_types':dict(Counter(r['resource_type'] for r in resources)),'landing_checked':sum(r['checked_at'] is not None for r in resources),'pdf_samples':len(samples),'source_sections':20,'chapters':[{'chapter_id':cid,'resources':len(rr:=[r for r in resources if cid in r['chapter_ids']]),'types':dict(Counter(r['resource_type'] for r in rr)),'content_categories':dict(Counter(r['content_category'] for r in rr))} for cid in range(1,16)]})
    print(json.dumps({'resources':len(resources),'checked':sum(r['checked_at'] is not None for r in resources),'html_profiles':len(html_profiles),'pdf_samples':len(samples),'assets':len(assets)}))

if __name__=='__main__':
    main()
