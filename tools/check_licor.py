"""One-off, round 2: newest ArcGIS timestamp; how LI-COR Cloud's public dashboards fetch data; the v2 API's spec."""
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
        return e.code, e.headers.get('content-type'), e.read()[:3000].decode('utf-8', 'replace')
    except Exception as e:
        return None, None, repr(e)

AG = 'https://services7.arcgis.com/0vd30ZJwMECKNLFu/arcgis/rest/services/UNE_observations_data_layer_view/FeatureServer/0'
s, ct, b = get(AG + '/query?' + urllib.parse.urlencode({'where': '1=1', 'outStatistics': json.dumps([{'statisticType': 'max', 'onStatisticField': 'timestamp', 'outStatisticFieldName': 'tmax'}, {'statisticType': 'count', 'onStatisticField': 'OBJECTID', 'outStatisticFieldName': 'n'}]), 'f': 'json'}))
log('== ArcGIS max timestamp', b[:600])

# the app's chunks
s, ct, js = get('https://www.licor.cloud/assets/index-C5OyW5kj.js', n=8_000_000)
mw = sorted(set(re.findall(r'["\'`](/[a-zA-Z0-9_\-/${}.:]*)["\'`]', js)))
log('== path-like strings in main bundle containing api/public/dashboard/device/data/logger/widget:')
log([p for p in mw if re.search(r'public|dashboard|device|data|logger|widget|share|token|auth|v\d', p, re.I)][:400])
for m in re.finditer(r'api-middleware\.licor\.cloud', js):
    log('-- ctx', js[max(0, m.start()-400):m.end()+400].replace('\n', ' '))
chunks = sorted(set(re.findall(r'(DashboardPage-[A-Za-z0-9_\-]+\.js|DashboardShareButton-[A-Za-z0-9_\-]+\.js|[A-Za-z]*[Pp]ublic[A-Za-z0-9_\-]*\.js|[A-Za-z]*Widget[A-Za-z0-9_\-]*\.js)', js)))
log('== chunks', chunks)
for c in chunks[:25]:
    s2, ct2, cj = get('https://www.licor.cloud/assets/' + c, n=3_000_000)
    paths = sorted(set(re.findall(r'["\'`](/[a-zA-Z0-9_\-/${}.:?=&]*)["\'`]', cj)))
    log('--', c, s2, len(cj), [p for p in paths if len(p) > 2][:120])
    for m in re.finditer(r'public', cj):
        log('   ctx', cj[max(0, m.start()-200):m.end()+200].replace('\n', ' '))
        break

# swagger spec
s, ct, b = get('https://api.licor.cloud/v2/docs/swagger-initializer.js'); log('== swagger init', s, b[:1500])
for u in re.findall(r'url:\s*["\']([^"\']+)', b) + ['https://api.licor.cloud/v2/docs/swagger.json', 'https://api.licor.cloud/v2/swagger.json', 'https://api.licor.cloud/v2/docs/openapi.yaml']:
    u = urllib.parse.urljoin('https://api.licor.cloud/v2/docs/', u)
    s, ct, b2 = get(u, n=5_000_000); log('spec', u, s, ct, len(b2))
    if s == 200:
        try:
            j = json.loads(b2)
            for p, v in j.get('paths', {}).items():
                log(' ', p, {m: (x.get('summary') or '')[:80] for m, x in v.items() if isinstance(x, dict)})
            log('security', json.dumps(j.get('components', {}).get('securitySchemes', j.get('securityDefinitions')))[:800])
        except Exception:
            log(b2[:3000])
        break
os.makedirs('ext', exist_ok=True); open('ext/licor_check.txt', 'w').write('\n'.join(OUT))
