"""List the LI-COR Cloud devices and sensor channels this token can see, using the documented API
(https://api.licor.cloud, GET /v2/devices?includeSensors=true, 'Authorization: Bearer <token>').

Run by .github/workflows/licor-discover.yml with the LICOR_TOKEN secret. Prints device names, serial numbers,
and each sensor's measurement and units (none of this is secret), and saves the raw answer to licor_devices.json
so the station fetcher can be written against the real field names. A 3-day data sample per device is saved too.
"""
import json
import os
import sys
import time
import urllib.request

BASE = 'https://api.licor.cloud'
TOKEN = os.environ.get('LICOR_TOKEN', '').strip()
if not TOKEN:
    sys.exit('LICOR_TOKEN is not set')


def get(path):
    for attempt in range(5):
        req = urllib.request.Request(BASE + path, headers={'Authorization': f'Bearer {TOKEN}', 'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:            # throttled: wait and try again
                time.sleep(10 * (attempt + 1))
                continue
            raise
    raise RuntimeError('still throttled after 5 tries')


def walk(o, depth=0, out=None):
    """Field names at each level, so the structure is visible in the log."""
    out = out if out is not None else []
    if isinstance(o, dict):
        out.append('  ' * depth + '{' + ', '.join(sorted(o)) + '}')
        for v in o.values():
            if isinstance(v, (dict, list)):
                walk(v, depth + 1, out)
                break
    elif isinstance(o, list) and o:
        walk(o[0], depth, out)
    return out


devs = get('/v2/devices?includeSensors=true')
json.dump(devs, open('licor_devices.json', 'w'), indent=1)
print('Structure of /v2/devices:')
print('\n'.join(walk(devs)))
items = devs.get('devices', devs.get('data', devs)) if isinstance(devs, dict) else devs
print(f'\n{len(items)} devices')
for d in items:
    sn = d.get('deviceSerialNumber') or d.get('serialNumber') or d.get('serial')
    print(f"\n== {d.get('deviceName') or d.get('name')} · serial {sn} · {d.get('deviceType') or d.get('model') or ''}")
    for s in d.get('sensors', []) or []:
        print('   ', {k: v for k, v in s.items() if not isinstance(v, (dict, list))})

now = int(time.time() * 1000)
samples = {}
for d in items:
    sn = d.get('deviceSerialNumber') or d.get('serialNumber') or d.get('serial')
    if not sn:
        continue
    try:
        r = get(f'/v2/data?deviceSerialNumber={sn}&startTime={now - 3 * 86400000}&endTime={now}')
        samples[str(sn)] = r
        print(f'\nData sample for {sn}:')
        print('\n'.join(walk(r)))
        for x in r.get('sensors', []):
            for dd in x.get('data', [])[:1]:
                print('   ', x.get('sensorSerialNumber'), dd.get('measurementType'), dd.get('units'), dd.get('dataType'), x.get('totalRecords'), json.dumps(dd.get('records', [])[:2]))
    except Exception as e:
        print(f'\nData sample for {sn} failed: {e}')
json.dump(samples, open('licor_sample.json', 'w'), indent=1)
