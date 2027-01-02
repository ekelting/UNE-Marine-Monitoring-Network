"""
fetch_licor.py — new readings for a UNE weather / environmental station from LI-COR Cloud
(documented API: https://api.licor.cloud, GET /v2/data?deviceSerialNumber=…&startTime=…&endTime=… (epoch ms),
'Authorization: Bearer <LICOR_TOKEN>'; up to 100,000 records per call, HTTP 429 = slow down).

site.json → "licor": {"device": "<serial>", "map": {"<sensorSerialNumber>": "<column>"}}
Each LI-COR sensor is written into the station's existing column (matched one-to-one against the old ArcGIS feed over
Dec 1–10, 2026), so the record carries on unbroken. Readings are kept on the station's 5-minute grid.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

import pandas as pd

from fetch import CFG, ROOT, read_all, write_months   # same CSV layout as the ArcGIS fetcher

BASE = 'https://api.licor.cloud'
LC = CFG['licor']
MAP = LC['map']
WINDOW = pd.Timedelta(days=LC.get('window_days', 7))


def get(path, token):
    for a in range(6):
        req = urllib.request.Request(BASE + path, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                time.sleep(15 * (a + 1))
                continue
            raise
        except urllib.error.URLError:
            time.sleep(15 * (a + 1))
    raise RuntimeError('LI-COR Cloud did not answer after 6 tries')


def window(t0, t1, token):
    """One request; if LI-COR says there is more, split the window in half."""
    ms = lambda t: int(t.timestamp() * 1000)  # noqa: E731
    r = get(f'/v2/data?deviceSerialNumber={LC["device"]}&startTime={ms(t0)}&endTime={ms(t1)}', token)
    if r.get('moreResults') and t1 - t0 > pd.Timedelta(hours=6):
        mid = t0 + (t1 - t0) / 2
        return window(t0, mid, token) + window(mid, t1, token)
    cols = []
    for s in r.get('sensors', []):
        col = MAP.get(s.get('sensorSerialNumber'))
        if not col:
            continue
        for d in s.get('data', []):
            rec = d.get('records') or []
            if rec:
                x = pd.Series([v for _, v in rec], index=pd.to_datetime([t for t, _ in rec], unit='ms', utc=True), dtype=float, name=col)
                cols.append(x)
    return cols


def main(max_minutes=40):
    token = os.environ.get('LICOR_TOKEN', '').strip()
    if not token:
        sys.exit('LICOR_TOKEN is not set')
    t_start = time.time()
    data = os.path.join(ROOT, 'data')
    obs_dir = os.path.join(data, 'obs')
    old = read_all(obs_dir)
    since = (old.index.max() if len(old) else pd.Timestamp(CFG.get('start_utc', '2025-12-01T00:00:00Z'))) - pd.Timedelta(hours=2)
    # a sensor added to the map (or a new column) with little history yet: go back to the station's start once to fill it in
    have = {c: (old[c].notna().sum() if c in old else 0) for c in set(MAP.values())}
    if len(old) and any(n < 0.5 * len(old[old.index > old.index.max() - pd.Timedelta(days=30)]) for n in have.values()) and not os.path.exists(os.path.join(ROOT, 'data', '.licor_backfilled')):
        since = pd.Timestamp(LC.get('backfill_from', CFG.get('start_utc', '2025-12-01T00:00:00Z')))
        print(f'Backfilling new LI-COR channels from {since:%Y-%m-%d}')
        backfilling = True
    else:
        backfilling = False
    now = pd.Timestamp.now(tz='UTC')
    parts, errors, t0 = [], [], since
    while t0 < now:
        t1 = min(t0 + WINDOW, now)
        try:
            parts += window(t0, t1, token)
        except urllib.error.HTTPError as e:
            if e.code == 400 and t1 < now:      # LI-COR refuses a window from before the device or sensor existed: skip ahead
                print(f'  LI-COR has nothing for {t0:%Y-%m-%d}–{t1:%Y-%m-%d} (HTTP 400); skipping ahead')
                t0 = t1
                continue
            errors.append(f'LI-COR {t0:%Y-%m-%d}: {e}')
            break
        except Exception as e:  # noqa: BLE001
            errors.append(f'LI-COR {t0:%Y-%m-%d}: {e}')
            break
        t0 = t1
        if time.time() - t_start > max_minutes * 60:
            print('::warning::time limit reached — the rest is fetched next hour')
            break
    # long gaps in the stored record: ask LI-COR for each one once more, in case the readings reached the cloud late. Each gap is asked about once.
    try:
        asked = json.load(open(os.path.join(data, 'state.json'))).get('gaps_asked', {})
    except (OSError, ValueError):
        asked = {}
    if len(old) and not errors:
        d = old.index.to_series().diff()
        for g1 in d.index[(d > pd.Timedelta(hours=1)).values]:
            g0 = g1 - d[g1]
            k = f'{g0:%Y-%m-%dT%H:%MZ}'
            if k in asked:
                continue
            if time.time() - t_start > max_minutes * 30:
                break
            try:
                got = []
                t0 = g0
                while t0 < g1:
                    got += window(t0, min(t0 + WINDOW, g1), token)
                    t0 += WINDOW
                asked[k] = int(max((len(x) for x in got), default=0))
                parts += got
            except urllib.error.HTTPError as e:
                if e.code != 400:
                    break
                asked[k] = 0
            except Exception as e:  # noqa: BLE001 — try again next hour
                print(f'::warning::gap {k}: {e}')
                break
            print(f'  gap {k} → {g1:%Y-%m-%dT%H:%MZ}: LI-COR sent {asked[k]} readings')
    rows = 0
    if parts:
        new = pd.concat([p.groupby(level=0).mean() for p in parts], axis=1)
        new = new.T.groupby(level=0).first().T                          # the same column from two windows → one
        new.index = new.index.round('1min')
        new = new.groupby(level=0).mean()
        new = new[new.index.minute % 5 == 0]                            # the station's 5-minute grid (water level logs every minute)
        new.index.name = 'time_utc'
        new = new.dropna(how='all')
        rows = len(new)
        if rows:
            both = new.combine_first(old).sort_index() if len(old) else new   # LI-COR values win; anything it doesn't send is kept
            both = both[list(old.columns) + [c for c in both.columns if c not in old.columns]] if len(old) else both
            touched = new.index.tz_convert(None).to_period('M').unique()
            write_months(both[both.index.tz_convert(None).to_period('M').isin(touched)], obs_dir)
            print(f'🛰️  {rows:,} readings from LI-COR Cloud ({new.index.min():%Y-%m-%d %H:%M} → {new.index.max():%Y-%m-%d %H:%M} UTC); '
                  f'{len(both):,} stored; columns: {", ".join(sorted(new.columns))}')
    if not rows:
        print('No new readings.')
    allobs = read_all(obs_dir)
    st = {'last_run': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'last_errors': errors, 'source': 'LI-COR Cloud', 'gaps_asked': asked}
    if len(allobs):
        st['last_obs'] = allobs.index.max().strftime('%Y-%m-%dT%H:%M:%SZ')
    os.makedirs(data, exist_ok=True)
    json.dump(st, open(os.path.join(data, 'state.json'), 'w'), indent=2)
    for e in errors:
        print(f'::warning::{e}')
    if errors and not rows:
        sys.exit(1)
    if backfilling and not errors:
        open(os.path.join(ROOT, 'data', '.licor_backfilled'), 'w').write(pd.Timestamp.now(tz='UTC').isoformat())


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-minutes', type=float, default=40)
    main(ap.parse_args().max_minutes)
