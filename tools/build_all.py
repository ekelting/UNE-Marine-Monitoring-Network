"""
build_all.py — builds the whole website into site/:
  site/index.html              the network home page (web/home.py; reads each buoy's data/latest.json live)
  site/<slug>/index.html       each buoy's full dashboard, plus its spreadsheet and CSV downloads
One buoy failing to build never stops the others.     Usage:  python tools/build_all.py [--out site] [--only slug]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = {'wave': 'wave', 'wq': 'sonde', 'station': 'station', 'radar': 'radar', 'seismo': 'seismo', 'gauge': 'gauges'}


def fetch_ndbc(path, station='44007'):
    """Latest wave and wind reading from NOAA buoy 44007 (off Portland) for the trip check. Skipped quietly if NDBC is unreachable."""
    import json, urllib.request
    from datetime import datetime, timezone
    try:
        txt = urllib.request.urlopen(urllib.request.Request(f'https://www.ndbc.noaa.gov/data/realtime2/{station}.txt',
                                     headers={'User-Agent': 'UNE-Marine-Monitoring-Network/1.0'}), timeout=30).read().decode()
        head = txt.splitlines()[0].lstrip('#').split()
        num = lambda v: None if v in ('MM', '') else float(v)
        out = {}
        for line in txt.splitlines()[2:50]:                  # newest first; take the newest value of each field
            r = dict(zip(head, line.split()))
            t = datetime(int(r['YY']), int(r['MM']), int(r['DD']), int(r['hh']), int(r['mm']), tzinfo=timezone.utc)
            for k, key in (('WVHT', 'wvht_m'), ('DPD', 'dpd_s'), ('MWD', 'mwd_deg'), ('WSPD', 'wspd_ms'), ('GST', 'gst_ms'), ('WDIR', 'wdir_deg'), ('WTMP', 'wtmp_c')):
                if key not in out and num(r.get(k, 'MM')) is not None:
                    out[key] = num(r[k])
                    if key == 'wvht_m':
                        out['time'] = t.isoformat()
        out.setdefault('time', None); out['station'] = station
        json.dump(out, open(path, 'w'))
        print(f'NOAA buoy {station}: {out}')
    except Exception as e:
        print(f'::warning::NOAA buoy {station} unavailable ({e}); the trip check falls back to the local buoy')


def fetch_tides(path, station='8418606'):
    """NOAA high/low tide predictions for Camp Ellis, for the home page's tide plot (the page asks NOAA itself first)."""
    import urllib.request
    from datetime import datetime, timedelta
    try:
        d = (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')
        url = ('https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=predictions&application=UNE_buoy'
               f'&begin_date={d}&range=96&datum=MLLW&station={station}&time_zone=lst_ldt&units=english&interval=hilo&format=json')
        j = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'UNE-Marine-Monitoring-Network/1.0'}), timeout=30).read())
        if j.get('predictions'):
            json.dump(j, open(path, 'w'))
    except Exception as e:
        print(f'::warning::NOAA tide predictions unavailable ({e}); the home page asks NOAA from the browser instead')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'site'))
    ap.add_argument('--only', default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    buoys = json.load(open(os.path.join(ROOT, 'buoys.json')))
    failed = []
    for b in buoys:
        if a.only and b['slug'] != a.only:
            continue
        bdir = os.path.join(ROOT, 'buoys', b['slug'])
        if not os.path.exists(os.path.join(bdir, 'data')):
            print(f'::warning::{b["name"]}: no data folder yet — skipped')
            failed.append(b['name'])
            continue
        print(f'\n===== {b["name"]} ({b["slug"]}) =====', flush=True)
        r = subprocess.run([sys.executable, os.path.join(ROOT, CODE[b['kind']], 'build.py'),
                            '--data', os.path.join(bdir, 'data'), '--out', os.path.join(a.out, b['slug'])],
                           env=dict(os.environ, BUOY_DIR=bdir, SITE_OUT=os.path.abspath(a.out)))
        if r.returncode:
            print(f'::error::{b["name"]} failed to build (exit {r.returncode}); its previous page is not updated this hour')
            failed.append(b['name'])
    TAKEN = {'saco-bay'}                  # addresses now used by other pages (saco-bay is the storybook): never write a redirect there
    for b in buoys:                       # old addresses of renamed buoys forward to the current page
        for old in b.get('aliases') or []:
            if old in TAKEN:
                continue
            os.makedirs(os.path.join(a.out, old), exist_ok=True)
            page = (f'<!doctype html><meta charset="utf-8"><title>Moved to {b["name"]}</title>'
                    f'<meta http-equiv="refresh" content="0; url=../{b["slug"]}/"><link rel="canonical" href="../{b["slug"]}/">'
                    f'<p>This buoy is now called <b>{b["name"]}</b>: <a href="../{b["slug"]}/">go to its page</a>.</p>')
            open(os.path.join(a.out, old, 'index.html'), 'w').write(page)
    if not a.only and os.path.exists(os.path.join(ROOT, 'analysis', 'build.py')):   # the network-wide Analysis page
        print('\n===== Analysis page =====', flush=True)
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'analysis', 'build.py'), '--site', a.out])
        if r.returncode:
            print('::warning::the Analysis page failed to build; its previous version is not updated this hour')
    # Coastal modern theme: photos, instrument drawings, shared CSS/JS for the static pages
    shutil.copytree(os.path.join(ROOT, 'web', 'img'), os.path.join(a.out, 'img'), dirs_exist_ok=True)
    sys.path.insert(0, os.path.join(ROOT, 'shared'))
    import theme
    theme.write_static(a.out)
    sys.path.insert(0, os.path.join(ROOT, 'web'))
    import home                                  # the network home page (live numbers load in the browser)
    home.build(a.out)
    import pages                                 # About, Teach with it, Compare the stations
    pages.build(a.out)
    import newplots                              # charts that need several stations' data, added once every page is there
    newplots.inject(a.out)
    for f in ('basemaps.js', 'tripcheck.js', 'river.json', 'bands.json'):                     # the "On the water today" panel and the trip-check page
        shutil.copy(os.path.join(ROOT, 'web', f), os.path.join(a.out, f))
    os.makedirs(os.path.join(a.out, 'trip-check'), exist_ok=True)
    tc = open(os.path.join(ROOT, 'web', 'trip-check', 'index.html'), encoding='utf-8').read()   # static page: give it the shared header, footer and tab icon
    import re
    tc = re.sub(r'<header class="site">.*?</header>', lambda m: theme.header('../', 'trip'), tc, count=1, flags=re.S)
    tc = re.sub(r'<footer class="site">.*?</footer>', lambda m: theme.footer(), tc, count=1, flags=re.S)
    tc = re.sub(r'<link rel="icon" href="[^"]*">', lambda m: theme.FAVICON, tc, count=1)
    tc = tc.replace('UNE Marine Monitoring Network</title>', theme.SITE_NAME + '</title>')
    open(os.path.join(a.out, 'trip-check', 'index.html'), 'w', encoding='utf-8').write(tc)
    fetch_ndbc(os.path.join(a.out, 'ndbc-44007.json'))
    fetch_tides(os.path.join(a.out, 'tides.json'))
    shutil.copy(os.path.join(ROOT, 'buoys.json'), os.path.join(a.out, 'buoys.json'))
    open(os.path.join(a.out, '.nojekyll'), 'w').close()
    print(f'\n✅ built {len(buoys) - len(failed)} of {len(buoys)} buoy pages' + (f' — failed: {", ".join(failed)}' if failed else ''))
    if len(failed) == len(buoys):
        sys.exit(1)


if __name__ == '__main__':
    main()
