"""
fetch.py — the Ram Island seismometer (Raspberry Shake AM.RB3CB), every hour on GitHub Actions.

Raspberry Shake publishes every station's record on its public FDSN server (data.raspberryshake.org), and the USGS
publishes the world's earthquakes on its FDSN event service. Each run:
  1. downloads the newest hours of ground motion (vertical channel, 100 readings a second),
  2. turns each 10 minutes into two numbers and appends them to data/shake/shake_YYYY-MM.csv:
       rumble = how hard the ground shakes at 1-10 Hz (waves breaking on the island, wind, people)
       hum    = how hard it shakes at 0.1-0.4 Hz (the ocean "microseism": storm waves far out at sea pressing on the sea floor)
     both in micrometers per second, using the median of the ten 1-minute values so a passing footstep or quake doesn't count,
  3. keeps a 6-second min/max trace of the last 2 days for the drum chart (data/heli/heli_YYYY-MM-DD.json),
  4. asks the USGS for earthquakes in the same hours and checks whether each one shows up on Ram Island (data/quakes.csv),
  5. fills in older history a day or two per run, back to the day the station started.
The raw waveforms are not stored (they stay on Raspberry Shake's server).

Usage:  python seismo/fetch.py [--max-minutes 40]
"""
import argparse
import json
import os
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUOY_DIR = os.environ.get('BUOY_DIR', os.path.join(ROOT, 'buoys', 'ram-island-seismometer'))
DATA = os.path.join(BUOY_DIR, 'data')
CFG = json.load(open(os.path.join(BUOY_DIR, 'site.json')))
STATE = os.path.join(DATA, 'state.json')
UA = {'User-Agent': 'UNE-Marine-Monitoring-Network/1.0'}
LAT, LON = CFG['mooring_lat'], CFG['mooring_lon']
_s = pd.Timestamp(CFG['start_utc'])
START = _s.tz_convert('UTC') if _s.tzinfo else _s.tz_localize('UTC')
BANDS = {'rumble': (1.0, 10.0), 'hum': (0.1, 0.4)}
QUAKE_RULES = [(5.5, 20038), (4.0, 3000), (2.0, 500)]      # (minimum magnitude, within km): which earthquakes are checked


def load_state():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}


def save_state(s):
    os.makedirs(DATA, exist_ok=True)
    json.dump(s, open(STATE, 'w'), indent=1)


# ---------------- the numbers ----------------
def band_rms(tr, lo, hi, step=60):
    """Median of 1-minute RMS values per 10 minutes, in µm/s. tr: ground velocity (m/s), response removed."""
    x = tr.copy()
    x.filter('bandpass', freqmin=lo, freqmax=hi, corners=4, zerophase=True)
    sr = x.stats.sampling_rate
    v = x.data.astype(float) * 1e6
    t0 = pd.Timestamp(x.stats.starttime.datetime).tz_localize('UTC')
    n = int(step * sr)
    k = len(v) // n
    if k == 0:
        return pd.Series(dtype=float)
    m = np.sqrt(np.nanmean(v[:k * n].reshape(k, n) ** 2, axis=1))
    s = pd.Series(m, index=t0 + pd.to_timedelta(np.arange(k) * step, unit='s'))
    return s.resample('10min').median()


def heli(tr, step=6.0):
    """Min and max of the 0.7-10 Hz ground velocity in every 6 seconds (µm/s): enough to draw the drum chart."""
    x = tr.copy()
    x.filter('bandpass', freqmin=0.7, freqmax=10, corners=4, zerophase=True)
    sr = x.stats.sampling_rate
    v = x.data.astype(float) * 1e6
    n = int(step * sr)
    k = len(v) // n
    t0 = pd.Timestamp(x.stats.starttime.datetime).tz_localize('UTC')
    if k == 0:
        return {}
    a = v[:k * n].reshape(k, n)
    return {(t0 + pd.Timedelta(seconds=i * step)).floor('6s'): (float(np.nanmin(a[i])), float(np.nanmax(a[i]))) for i in range(k)}


class Shake:
    """Ground velocity from Raspberry Shake's public FDSN server."""
    def __init__(self):
        from obspy.clients.fdsn import Client
        for attempt in range(3):            # the Raspberry Shake server is sometimes briefly down (502/504)
            try:
                self.c = Client(base_url=CFG['fdsn'].replace('/fdsnws', ''), timeout=120)
                self.inv = self.c.get_stations(network=CFG['network'], station=CFG['station'], level='response')
                return
            except Exception as e:
                print(f'::warning::Raspberry Shake server not answering ({str(e).splitlines()[0]}), attempt {attempt + 1} of 3')
                if attempt == 2:
                    raise
                time.sleep(30)

    def trace(self, t0, t1):
        """Vertical ground velocity (m/s) between two UTC times, or None if there is no data."""
        from obspy import UTCDateTime
        pad = 120
        try:
            st = self.c.get_waveforms(CFG['network'], CFG['station'], '*', CFG.get('channels', 'EHZ,SHZ'),
                                      UTCDateTime(t0.to_pydatetime()) - pad, UTCDateTime(t1.to_pydatetime()) + pad)
        except Exception as e:
            if 'No data' in str(e) or '204' in str(e):
                return None
            raise
        if not len(st):
            return None
        st = st.select(component='Z') or st
        st.merge(method=1, fill_value='interpolate')
        tr = st[0]
        tr.detrend('demean')
        tr.remove_response(inventory=self.inv, output='VEL', pre_filt=[0.03, 0.06, 35, 45])
        tr.trim(UTCDateTime(t0.to_pydatetime()), UTCDateTime(t1.to_pydatetime()))
        return tr


# ---------------- storage ----------------
def append_rows(rows):
    """rows: DataFrame indexed by UTC time with rumble/hum columns. Merged into monthly files (newest value wins)."""
    if rows is None or not len(rows):
        return
    os.makedirs(os.path.join(DATA, 'shake'), exist_ok=True)
    for per, g in rows.groupby(rows.index.strftime('%Y-%m')):
        p = os.path.join(DATA, 'shake', f'shake_{per}.csv')
        old = pd.DataFrame()
        if os.path.exists(p):
            old = pd.read_csv(p)
            old.index = pd.to_datetime(old.pop('time_utc'), utc=True)
        new = pd.concat([old, g]).sort_index()
        new = new[~new.index.duplicated(keep='last')]
        new.round(4).to_csv(p, index_label='time_utc', date_format='%Y-%m-%dT%H:%M:%SZ')


def save_heli(points):
    if not points:
        return
    d = os.path.join(DATA, 'heli')
    os.makedirs(d, exist_ok=True)
    by_day = {}
    for t, mm in points.items():
        by_day.setdefault(t.strftime('%Y-%m-%d'), {})[t.strftime('%H:%M:%S')] = [round(mm[0], 3), round(mm[1], 3)]
    for day, x in by_day.items():
        p = os.path.join(d, f'heli_{day}.json')
        old = json.load(open(p)) if os.path.exists(p) else {}
        old.update(x)
        json.dump(dict(sorted(old.items())), open(p, 'w'), separators=(',', ':'))
    keep = sorted(os.listdir(d))[-3:]          # only the last 3 days (UTC) are kept
    for f in os.listdir(d):
        if f not in keep:
            os.remove(os.path.join(d, f))


# ---------------- earthquakes ----------------
def usgs_quakes(t0, t1):
    """Earthquakes worth checking between two UTC times, from the USGS FDSN event service."""
    out = {}
    for mmin, rkm in QUAKE_RULES:
        q = dict(format='geojson', starttime=t0.strftime('%Y-%m-%dT%H:%M:%S'), endtime=t1.strftime('%Y-%m-%dT%H:%M:%S'),
                 minmagnitude=mmin, orderby='time-asc', limit=2000)
        if rkm < 20000:
            q.update(latitude=LAT, longitude=LON, maxradiuskm=rkm)
        r = requests.get(CFG['usgs_events'], params=q, headers=UA, timeout=60)
        if r.status_code == 204:
            continue
        r.raise_for_status()
        for f in r.json().get('features', []):
            out[f['id']] = f
    return list(out.values())


def quake_snr(v, sr, t_start, tp, km):
    """Signal-to-noise of an expected earthquake arrival in a velocity record (numpy array, sampling rate, start time)."""
    n = int(5 * sr)
    k = len(v) // n
    if k < 20:
        return np.nan
    e = np.sqrt(np.mean(v[:k * n].reshape(k, n) ** 2, axis=1))
    tt = np.array([(t_start + pd.Timedelta(seconds=i * 5 + 2.5) - tp).total_seconds() for i in range(k)])
    pre, post = (tt > -140) & (tt < -15), (tt > -5) & (tt < 420)
    if not pre.any() or not post.any():
        return np.nan
    noise = np.median(e[pre])
    return float(e[post].max() / noise) if noise > 0 else np.nan


def felt_word(snr):
    return 'clear' if snr >= 6 else 'faint' if snr >= 3 else 'not felt'


def check_quake(shake, f):
    """Does this earthquake show up on Ram Island? Signal-to-noise around the expected first arrival."""
    from obspy.geodetics import gps2dist_azimuth, kilometers2degrees
    from obspy.taup import TauPyModel
    lon, lat, dep = f['geometry']['coordinates']
    p = f['properties']
    km = gps2dist_azimuth(LAT, LON, lat, lon)[0] / 1000
    deg = kilometers2degrees(km)
    t_origin = pd.Timestamp(p['time'], unit='ms', tz='UTC')
    arr = TauPyModel('iasp91').get_travel_times(source_depth_in_km=max(dep or 0, 0), distance_in_degree=deg,
                                                phase_list=['P', 'p', 'Pdiff', 'PKP', 'PKIKP'])
    tp = t_origin + pd.Timedelta(seconds=arr[0].time if arr else deg * 12)
    row = dict(id=f['id'], time_utc=t_origin.strftime('%Y-%m-%dT%H:%M:%SZ'), mag=p.get('mag'), place=p.get('place') or '', lat=lat, lon=lon,
               depth_km=dep, dist_km=round(km, 1), arrival_utc=tp.strftime('%Y-%m-%dT%H:%M:%SZ'), snr=np.nan, felt='no data')
    tr = shake.trace(tp - pd.Timedelta('150s'), tp + pd.Timedelta('480s'))
    if tr is None:
        return row
    lo, hi = (1.0, 10.0) if km < 300 else (0.7, 5.0) if km < 2500 else (0.5, 2.0)
    x = tr.copy()
    x.filter('bandpass', freqmin=lo, freqmax=hi, corners=4, zerophase=True)
    snr = quake_snr(x.data.astype(float), x.stats.sampling_rate, pd.Timestamp(x.stats.starttime.datetime).tz_localize('UTC'), tp, km)
    if np.isfinite(snr):
        row['snr'], row['felt'] = round(snr, 2), felt_word(snr)
    return row


def save_quakes(rows):
    if not rows:
        return
    p = os.path.join(DATA, 'quakes.csv')
    old = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
    new = pd.concat([old, pd.DataFrame(rows)]).drop_duplicates('id', keep='last').sort_values('time_utc')
    new.to_csv(p, index=False)


# ---------------- one run ----------------
def process(shake, t0, t1, keep_heli=False):
    tr = shake.trace(t0, t1)
    if tr is None:
        return 0
    rows = pd.DataFrame({k: band_rms(tr, *b) for k, b in BANDS.items()})
    rows = rows[(rows.index >= t0) & (rows.index < t1)]
    append_rows(rows)
    if keep_heli:
        save_heli(heli(tr))
    return len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-minutes', type=float, default=40)
    ap.add_argument('--backfill-hours', type=int, default=48)
    a = ap.parse_args()
    t_end = time.time() + a.max_minutes * 60
    st = load_state()
    now = pd.Timestamp.now(tz='UTC').floor('10min') - pd.Timedelta('20min')     # give the server a little time to receive the newest data
    done = pd.Timestamp(st['done_until']) if st.get('done_until') else now - pd.Timedelta('48h')
    st.setdefault('back_from', done.isoformat())
    shake = Shake()
    spans = []
    # 1. the newest hours, oldest first, an hour at a time
    t = done
    while t < now and time.time() < t_end:
        t2 = min(t + pd.Timedelta('1h'), now)
        n = None
        for attempt in range(2):            # the Raspberry Shake server sometimes times out (504): try once more, then stop and keep what we have
            try:
                n = process(shake, t, t2, keep_heli=(now - t2) < pd.Timedelta('50h'))
                break
            except Exception as e:
                print(f'::warning::{t:%Y-%m-%d %H:%M} UTC not fetched ({str(e).splitlines()[0]}){"; trying again" if attempt == 0 else "; carrying on next run"}')
                time.sleep(20)
        if n is None:
            break
        print(f'{t:%Y-%m-%d %H:%M} → {t2:%H:%M} UTC: {n} ten-minute values')
        spans.append((t, t2))
        t = t2
        st['done_until'] = t.isoformat()
        save_state(st)
    # 2. history, newest first, until the time or the hour budget runs out. The server often cuts a download short or times out,
    #    so each hour gets two tries, then two more as half hours. An hour that still fails is set aside in state['gaps'] and tried
    #    again on later runs. Two bad hours in a row mean the server itself is down: stop, and start from the same place next run.
    def fetch_span(t0, t1, split=True):
        msg = 'out of time'
        for attempt in range(2):
            if time.time() > t_end - 120:
                return False
            try:
                process(shake, t0, t1)
                return True
            except Exception as e:
                msg = (str(e).splitlines() or ['unknown error'])[0][:120]
                time.sleep(10)
        if split:
            mid = t0 + (t1 - t0) / 2
            return fetch_span(mid, t1, False) and fetch_span(t0, mid, False)
        print(f'::warning::history {t0:%Y-%m-%d %H:%M} UTC not fetched ({msg})')
        return False
    hours = 0
    gaps = [pd.Timestamp(g) for g in st.get('gaps', [])]
    for g in gaps[:3]:                                          # a few set-aside hours first
        if not fetch_span(g, g + pd.Timedelta('1h')):
            gaps = [x for x in gaps if x != g] + [g]            # to the back of the line, so others get a turn
            break
        gaps = [x for x in gaps if x != g]
        spans.append((g, g + pd.Timedelta('1h')))
    back, bad = pd.Timestamp(st['back_from']), None             # bad: an hour that just failed, not yet set aside
    while back > START and hours < a.backfill_hours and time.time() < t_end - 180:
        t0 = max(back - pd.Timedelta('1h'), START)
        if not fetch_span(t0, back):
            if bad is not None or time.time() > t_end - 180:
                if bad is not None:                             # stuck at the same place three runs in a row: set both hours aside and move on
                    k = st['stuck'][1] + 1 if (st.get('stuck') or [None])[0] == bad.isoformat() else 1
                    st['stuck'] = [bad.isoformat(), k]
                    if k >= 3:
                        gaps += [bad, t0]
                        st['back_from'] = t0.isoformat()
                        del st['stuck']
                break
            bad = t0
            back = t0
            continue
        if bad is not None:                                     # the hour after it worked, so that one hour really is the problem
            gaps.append(bad)
            bad = None
        spans.append((t0, back))
        back = t0
        hours += 1
        st['back_from'] = back.isoformat()
        st['gaps'] = [g.isoformat() for g in gaps]
        save_state(st)
    back = pd.Timestamp(st['back_from'])
    st['gaps'] = [g.isoformat() for g in gaps]
    save_state(st)
    if hours:
        print(f'History: {hours} hour(s), now back to {back:%Y-%m-%d %H:%M} UTC')
    # 3. earthquakes in the hours just processed
    if spans and time.time() < t_end - 60:
        q0, q1 = min(s[0] for s in spans), max(s[1] for s in spans)
        qp = os.path.join(DATA, 'quakes.csv')
        try:
            fs = usgs_quakes(q0 - pd.Timedelta('2h'), q1)       # a far earthquake's waves arrive up to ~20 minutes after it
            seen = set(pd.read_csv(qp)['id']) if os.path.exists(qp) else set()
            rows = []
            for f in fs:
                if f['id'] in seen or time.time() > t_end - 30:
                    continue
                if pd.Timestamp(f['properties']['time'], unit='ms', tz='UTC') > q1 - pd.Timedelta('30min'):
                    continue            # its waves may not have arrived in the data yet: checked next run
                try:
                    rows.append(check_quake(shake, f))
                except Exception as e:
                    print(f'::warning::earthquake {f["id"]} not checked ({e})')
            save_quakes(rows)
            print(f'Earthquakes: {len(rows)} checked, {sum(r["felt"] in ("clear", "faint") for r in rows)} showed up on Ram Island')
        except Exception as e:
            print(f'::warning::USGS earthquake list unavailable ({e})')
    st['last_run'] = datetime.now(timezone.utc).isoformat()
    save_state(st)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:      # never fail the hourly run: whatever was fetched is already saved, and the next run carries on
        print(f'::warning::seismometer fetch stopped early ({str(e).splitlines()[0]}); carrying on next run')
