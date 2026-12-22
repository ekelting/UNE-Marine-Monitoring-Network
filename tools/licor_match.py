"""Match each LI-COR Cloud sensor to the station's existing ArcGIS columns over the days both cover (Dec 1–10, 2026),
so the new fetcher writes LI-COR data into the same columns and the record carries on unbroken. Prints a table; no secrets."""
import glob
import json
import os
import time
import urllib.request

import numpy as np
import pandas as pd

BASE = 'https://api.licor.cloud'
TOKEN = os.environ['LICOR_TOKEN'].strip()
DEVICES = {'ram-island': '22409083', 'une-363-woods': '22508107', 'biddeford-pool-marsh': '21983136', 'great-pond': '22411206'}


def get(path):
    for a in range(5):
        req = urllib.request.Request(BASE + path, headers={'Authorization': f'Bearer {TOKEN}', 'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(10 * (a + 1))
                continue
            raise


def licor(sn, t0, t1):
    out = {}
    r = get(f'/v2/data?deviceSerialNumber={sn}&startTime={t0}&endTime={t1}')
    for s in r.get('sensors', []):
        for d in s.get('data', []):
            rec = d.get('records') or []
            if rec:
                x = pd.Series([v for _, v in rec], index=pd.to_datetime([t for t, _ in rec], unit='ms', utc=True), dtype=float)
                out[f"{s['sensorSerialNumber']} {d.get('measurementType')} ({d.get('units')})"] = x[~x.index.duplicated()]
    return out, r.get('moreResults')


t0 = int(pd.Timestamp('2026-12-01T00:00Z').timestamp() * 1000)
t1 = int(pd.Timestamp('2026-12-11T00:00Z').timestamp() * 1000)
for slug, sn in DEVICES.items():
    fs = sorted(glob.glob(f'buoys/{slug}/data/obs/obs_2026-12.csv'))
    old = pd.read_csv(fs[0], index_col=0)
    old.index = pd.to_datetime(old.index, utc=True)
    L, more = licor(sn, t0, t1)
    print(f'\n===== {slug} (device {sn}) · {len(L)} LI-COR channels · moreResults={more}')
    for col in old.columns:
        o = pd.to_numeric(old[col], errors='coerce').dropna()
        if len(o) < 50:
            print(f'  {col:45s} (too few ArcGIS readings)')
            continue
        best = []
        for name, x in L.items():
            j = pd.concat([o, x.reindex(o.index, method='nearest', tolerance=pd.Timedelta('3min'))], axis=1).dropna()
            if len(j) < 50 or j.iloc[:, 1].std() == 0 or j.iloc[:, 0].std() == 0:
                continue
            c = j.iloc[:, 0].corr(j.iloc[:, 1])
            ratio = (j.iloc[:, 0].abs().mean() / j.iloc[:, 1].abs().mean()) if j.iloc[:, 1].abs().mean() else np.nan
            best.append((c, name, (j.iloc[:, 0] - j.iloc[:, 1]).abs().median(), ratio, len(j)))
        best.sort(reverse=True)
        for c, name, md, ratio, n in best[:2]:
            print(f'  {col:45s} ← {name:50s} r={c:.4f}  median|diff|={md:.4g}  ratio={ratio:.3g}  n={n}')
    print('  LI-COR channels:', ', '.join(L))
