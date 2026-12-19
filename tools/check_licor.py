"""One-off: is UNE's ArcGIS copy of the LI-COR stations stale, and can the LI-COR Cloud public dashboards be read without a token?"""
import json, re, urllib.request, urllib.parse, os

OUT = []
def log(*a):
    OUT.append(' '.join(str(x) for x in a)); print(*a)

UA = {'User-Agent': 'Mozilla/5.0 (monitoring-site diagnostics)'}
def get(url, data=None, hdr=None, n=200000):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, data=data, headers={**UA, **(hdr or {})}), timeout=40)
        return r.status, r.headers.get('content-type'), r.read()[:n].decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get('content-type'), e.read()[:2000].decode('utf-8', 'replace')
    except Exception as e:
        return None, None, repr(e)

AG = 'https://services7.arcgis.com/0vd30ZJwMECKNLFu/arcgis/rest/services/UNE_observations_data_layer_view/FeatureServer/0'
log('== ArcGIS layer fields')
s, ct, b = get(AG + '?f=json')
try:
    j = json.loads(b); log([f['name'] for f in j.get('fields', [])][:80])
except Exception:
    log(s, b[:500])
s, ct, b = get(AG + '/query?' + urllib.parse.urlencode({'where': '1=1', 'outFields': '*', 'orderByFields': 'OBJECTID DESC', 'resultRecordCount': 5, 'f': 'json'}))
log('== newest rows by OBJECTID'); log(b[:4000])

DASH = {'ram-island': 'https://www.licor.cloud/dashboards/6a139a1b-c78c-41a9-ab7d-5de23c30df70/true',
        'une-363-woods': 'https://www.licor.cloud/dashboards/54d0ff91-f31d-4ff6-8525-20be888a9e16/true',
        'biddeford-pool-marsh': 'https://www.licor.cloud/dashboards/public/770a7e23-f8d5-43b8-89b3-09802b408ef1/true',
        'great-pond': 'https://www.licor.cloud/dashboards/15334c54-dfe0-459e-aa86-a0e549681a3e/true'}
log('== dashboard page')
s, ct, html = get(DASH['ram-island'], n=400000); log(s, ct, len(html)); log(html[:1500])
srcs = re.findall(r'<script[^>]+src="([^"]+)"', html); log('scripts', srcs)
for src in srcs[:12]:
    u = urllib.parse.urljoin('https://www.licor.cloud/', src)
    s2, ct2, js = get(u, n=8_000_000)
    found = set(re.findall(r'https?://[a-zA-Z0-9.\-]*licor[a-zA-Z0-9.\-]*[a-zA-Z0-9/._\-]*', js))
    paths = set()
    for pat in [r'["\'`]([a-zA-Z0-9/_\-{}$.]*dashboard[a-zA-Z0-9/_\-{}$.]*)["\'`]', r'["\'`]([a-zA-Z0-9/_\-{}$.]*public[a-zA-Z0-9/_\-{}$.]*)["\'`]']:
        paths |= {p for p in re.findall(pat, js, re.I) if '/' in p}
    log('--', u, s2, len(js)); log('  urls', sorted(found)[:80]); log('  paths', sorted(paths)[:150])

log('== candidate public endpoints')
for slug, url in DASH.items():
    did = re.search(r'([0-9a-f\-]{36})', url).group(1)
    for cand in [f'https://api.licor.cloud/v1/dashboards/public/{did}', f'https://api.licor.cloud/v2/dashboards/public/{did}',
                 f'https://api.licor.cloud/v1/public/dashboards/{did}', f'https://api.licor.cloud/v2/public/dashboards/{did}',
                 f'https://api.licor.cloud/v1/dashboards/{did}', f'https://api.licor.cloud/v2/dashboards/{did}',
                 f'https://www.licor.cloud/api/dashboards/{did}', f'https://www.licor.cloud/api/public/dashboards/{did}']:
        s, ct, b = get(cand, hdr={'Accept': 'application/json'}); log(slug, s, ct, cand, '::', b[:300].replace('\n', ' '))
for u in ['https://api.licor.cloud/v2/docs', 'https://api.licor.cloud/v2/openapi.json', 'https://api.licor.cloud/openapi.json', 'https://api.licor.cloud/v2/docs/openapi.json']:
    s, ct, b = get(u, n=3_000_000); log('==', u, s, ct, len(b), b[:200].replace('\n', ' '))
    if s == 200 and 'json' in (ct or ''):
        try:
            j = json.loads(b); log('paths:')
            for p, v in j.get('paths', {}).items(): log(' ', p, list(v))
        except Exception as e: log(e)
os.makedirs('ext', exist_ok=True); open('ext/licor_check.txt', 'w').write('\n'.join(OUT))
