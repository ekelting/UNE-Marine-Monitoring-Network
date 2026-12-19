"""One-off, round 3: how LI-COR Cloud's public dashboard pages ask api-middleware.licor.cloud for data without signing in."""
import json, re, urllib.request, urllib.parse, os

OUT = []
def log(*a):
    OUT.append(' '.join(str(x) for x in a)); print(*a)

UA = {'User-Agent': 'Mozilla/5.0 (monitoring-site diagnostics)', 'Origin': 'https://www.licor.cloud', 'Referer': 'https://www.licor.cloud/'}
def get(url, data=None, hdr=None, n=200000, method=None):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, data=data, headers={**UA, **(hdr or {})}, method=method), timeout=40)
        return r.status, r.headers.get('content-type'), r.read()[:n].decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get('content-type'), e.read()[:3000].decode('utf-8', 'replace')
    except Exception as e:
        return None, None, repr(e)

s, ct, js = get('https://www.licor.cloud/assets/index-C5OyW5kj.js', n=8_000_000)
s, ct, dp = get('https://www.licor.cloud/assets/DashboardPage-Cbf99JsC.js', n=3_000_000)
s, ct, tc = get('https://www.licor.cloud/assets/TimeseriesChartWidget-5076684d-6TKZMrHH.js', n=3_000_000)
def ctx(src, pat, w=500, k=6, name=''):
    for i, m in enumerate(re.finditer(pat, src)):
        if i >= k: break
        log(f'-- {name} [{pat}]', src[max(0, m.start()-w):m.end()+w].replace('\n', ' '))
ctx(js, r'nonAuthenticatedApiConfig', 600, 10, 'main')
ctx(js, r'[Pp]ublic[A-Z][a-zA-Z]*\s*[:(=]', 300, 25, 'main')
ctx(dp, r'publicDashboard', 300, 12, 'page')
ctx(dp, r'queryTimeseries|timeseries', 250, 8, 'page')
ctx(tc, r'query|fetch|api', 200, 6, 'chart')

DIDS = {'ram-island': '6a139a1b-c78c-41a9-ab7d-5de23c30df70', 'une-363-woods': '54d0ff91-f31d-4ff6-8525-20be888a9e16',
        'biddeford-pool-marsh': '770a7e23-f8d5-43b8-89b3-09802b408ef1', 'great-pond': '15334c54-dfe0-459e-aa86-a0e549681a3e'}
MW = 'https://api-middleware.licor.cloud'
for slug, d in DIDS.items():
    for path in [f'/api/v1/dashboards/{d}', f'/dashboards/{d}', f'/api/v1/dashboards/public/{d}', f'/public/dashboards/{d}', f'/ui/dashboards/{d}', f'/api/v1/public/dashboards/{d}']:
        s, ct, b = get(MW + path, hdr={'Accept': 'application/json'}, n=20000)
        log(slug, s, ct, path, '::', b[:1500].replace('\n', ' '))
os.makedirs('ext', exist_ok=True); open('ext/licor_check.txt', 'w').write('\n'.join(OUT))
