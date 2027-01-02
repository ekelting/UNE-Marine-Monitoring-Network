"""
compute.py — runs every analysis on the Analysis page and returns one dict of results + chart data.
Inputs: the built station pages' hourly CSVs (site/<slug>/data), raw station files in buoys/, and the
outside records in analysis/ext/ (see fetch_ext.py). Each analysis is independent: if one fails, its
card is left out and the rest still build.
"""
import glob
import json
import os
import traceback

import numpy as np
import pandas as pd
from scipy import optimize, signal, stats
from scipy.integrate import solve_ivp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXT = os.path.join(HERE, 'ext')
TZ = 'America/New_York'
g = 9.81
SONDES = {'wood-island': 'Wood Island', 'jordan-point': 'Jordan Point', 'old-orchard-beach': 'Old Orchard Beach', 'goose-rocks-beach': 'Goose Rocks Beach'}
SHORE_NORMAL = 78           # degrees: direction a wave comes from when it hits the beach straight on. Maine Geological Survey, Saco Bay
                            # beach morphology Table 5B: the shore from the Saco River north jetty to Long Pond (Camp Ellis, Ferry Beach)
                            # trends 168°/348°, so it faces 78°. Same angle as the Shoreline Sandbox's Camp Ellis preset.
DECLINATION = -14.4         # magnetic declination at Saco Bay (degrees, west negative): NOAA WMM2025, as on the data site (the ZPulse compass has no declination setting)


class Ctx:
    def __init__(self, site):
        self.site = site

    def H(self, slug, f='hourly.csv'):
        p = os.path.join(self.site, slug, 'data', f)
        return pd.read_csv(p, parse_dates=['time_local'], index_col='time_local')

    @staticmethod
    def ext(name):
        return pd.read_csv(os.path.join(EXT, name))


def utc_to_local(idx):
    idx = pd.DatetimeIndex(pd.to_datetime(idx, utc=True))
    if idx.tz is None:
        idx = idx.tz_localize('UTC')
    return idx.tz_convert(TZ).tz_localize(None)


def lst(s, nd=3):
    return [None if (v is None or (isinstance(v, float) and not np.isfinite(v))) else round(float(v), nd) for v in s]


def ar1_infl(res):
    res = np.asarray(res); r = np.corrcoef(res[:-1], res[1:])[0, 1]
    return r, float(np.sqrt((1 + r) / (1 - r))) if r < 0.999 else 30.0


def kvec(T, h):
    w = 2 * np.pi / T; k = w ** 2 / g
    for _ in range(60):
        k = w ** 2 / (g * np.tanh(k * h))
    return k


# =========================================================================== outside records
def a_msl(C):
    m = C.ext('portland_monthly.csv')
    yr = m.groupby('Year').MSL.agg(['mean', 'count']); yr = yr[yr['count'] >= 11]['mean']
    x = yr.index.values.astype(float); r = stats.linregress(x, yr.values)
    _, infl = ar1_infl(yr.values - (r.intercept + r.slope * x))
    r30 = stats.linregress(x[-30:], yr.values[-30:])
    return dict(yr=yr.index.tolist(), v=lst(yr.values, 4), slope=r.slope, inter=r.intercept, ci=1.96 * r.stderr * infl,
                slope30=r30.slope, ci30=1.96 * r30.stderr * ar1_infl(yr.values[-30:] - (r30.intercept + r30.slope * x[-30:]))[1], first=int(x[0]), last=int(x[-1]), rise=r.slope * (x[-1] - x[0]),
                y78_24=float(yr[2024] - yr[1978]) if {1978, 2024} <= set(yr.index) else None)


def a_amax(C, msl):
    m = C.ext('portland_monthly.csv').dropna(subset=['Highest'])
    a = m.groupby('Year').Highest.agg(['max', 'count']); a = a[a['count'] >= 11]['max']
    now = pd.Timestamp.now().year
    adj = a + msl['slope'] * (now - a.index.values)
    c, loc, sc = stats.genextreme.fit(adj.values)
    rl = {str(T): float(stats.genextreme.ppf(1 - 1 / T, c, loc, sc)) for T in [2, 10, 50, 100]}
    rng = np.random.default_rng(0); bs = []
    for _ in range(300):
        s = rng.choice(adj.values, len(adj)); cc, ll, ss = stats.genextreme.fit(s); bs.append(stats.genextreme.ppf(0.99, cc, ll, ss))
    mhhw = float(m.MHHW.dropna().iloc[-228:].mean())
    top = a.sort_values(ascending=False).head(5)
    return dict(yr=a.index.tolist(), v=lst(adj.values), raw=lst(a.values), rl=rl, ci100=lst(np.percentile(bs, [5, 95])),
                top=[[int(y), float(v)] for y, v in top.items()], mhhw=mhhw, year=now)


def storms_ce(C):
    st = pd.read_csv(os.path.join(C.site, 'camp-ellis', 'data', 'storms.csv'), parse_dates=['start', 'end', 'peak_time'])
    return st


def a_surge(C):
    h = C.ext('portland_hourly.csv'); h.index = utc_to_local(h.time_utc)
    h = h[h.index >= h.index.max() - pd.Timedelta(days=365)]
    res = (h.obs_m - h.pred_m).dropna(); off = float(res.mean()); s = res - off
    sd = s.rolling(25, center=True, min_periods=18).mean().resample('3h').mean()
    st = storms_ce(C); st = st[st.end >= res.index.min()]
    ev = []
    for _, r in st.iterrows():
        seg = s[r.start - pd.Timedelta(hours=6):r.end + pd.Timedelta(hours=6)]
        if len(seg):
            ev.append([r.start.strftime('%b %d, %Y'), float(seg.max()), float(r.peak_hs)])
    ev.sort(key=lambda x: -x[1])
    obs = h.obs_m.dropna()
    return dict(t=sd.index.strftime('%Y-%m-%dT%H:%M').tolist(), v=lst(sd.values), off=off, max=float(s.max()),
                tmax=s.idxmax().strftime('%b %d, %Y'), top=ev[:4], storms=[[r.start.strftime('%Y-%m-%dT%H:%M'), r.end.strftime('%Y-%m-%dT%H:%M')] for _, r in st.iterrows()],
                hw=float(obs.max()), hw_t=obs.idxmax().strftime('%b %d, %Y'), hw_storm=bool(any((obs.idxmax() >= r.start - pd.Timedelta(hours=12)) and (obs.idxmax() <= r.end + pd.Timedelta(hours=12)) for _, r in st.iterrows())))


def doy_window_stats(series, base_years, half, smooth, funcs):
    base = series[(series.index.year >= base_years[0]) & (series.index.year <= base_years[1])].dropna()
    doy = base.index.dayofyear.values
    out = {k: [] for k in funcs}
    for d in range(1, 367):
        w = ((doy - d) % 366 <= half) | ((d - doy) % 366 <= half)
        v = base.values[w]
        for k, f in funcs.items():
            out[k].append(f(v) if len(v) else np.nan)
    return {k: pd.Series(v, index=range(1, 367)).rolling(smooth, center=True, min_periods=1).mean() if smooth else pd.Series(v, index=range(1, 367))
            for k, v in out.items()}


def a_sst(C):
    d = C.ext('ndbc44007_daily.csv'); d.index = pd.to_datetime(d.date); w = d.wtmp_c
    cl = doy_window_stats(w, (1991, 2020), 5, 31, {'clim': np.mean, 'p10': lambda v: np.percentile(v, 10), 'p90': lambda v: np.percentile(v, 90)})
    end = w.dropna().index.max(); cur = w[w.index > end - pd.Timedelta(days=365)]
    cd = cur.index.dayofyear
    an = cur.values - cl['clim'].loc[cd].values
    hot = cur.values > cl['p90'].loc[cd].values
    mhw = 0; k = 0
    for hv in hot:
        k = k + 1 if hv else 0
        if k == 5: mhw += 5
        elif k > 5: mhw += 1
    ma = pd.Series(an, index=cur.index).resample('ME').mean().dropna()
    ya = w.groupby(w.index.year).agg(['mean', 'count']); ya = ya[ya['count'] > 330]['mean']
    lr = stats.linregress(ya.index.values.astype(float), ya.values)
    ce = C.H('camp-ellis', 'sensors_hourly.csv').iloc[:, 0].resample('D').mean()
    ce = ce[ce.index > end - pd.Timedelta(days=365)]
    return dict(clim=lst(cl['clim']), p10=lst(cl['p10']), p90=lst(cl['p90']), t=cur.index.strftime('%Y-%m-%d').tolist(), v=lst(cur.values, 2),
                start=cur.index.min().strftime('%Y-%m-%d'), end=end.strftime('%Y-%m-%d'),
                ce_t=ce.index.strftime('%Y-%m-%d').tolist(), ce=lst(ce.values, 2), meanan=float(np.nanmean(an)), mhw=int(mhw),
                warm=[[k.strftime('%B'), float(v)] for k, v in ma.sort_values(ascending=False).head(2).items()],
                cold=[[k.strftime('%B'), float(v)] for k, v in ma.sort_values().head(2).items() if v < 0],
                yr=ya.index.tolist(), yv=lst(ya.values, 2), slope=lr.slope, p=lr.pvalue, nyears=len(ya))


def a_flow(C):
    q = C.ext('saco_daily.csv'); q.index = pd.to_datetime(q.date); q = q.q_cfs * 0.0283168
    end = q.index.max(); base = q[q.index < end - pd.Timedelta(days=365)]
    doy = base.index.dayofyear.values
    pct = {p: [] for p in [10, 50, 90]}
    for d in range(1, 367):
        w = ((doy - d) % 366 <= 3) | ((d - doy) % 366 <= 3)
        for p in pct:
            pct[p].append(float(np.percentile(base.values[w], p)))
    cur = q[q.index > end - pd.Timedelta(days=365)]
    rank = [float((base.values[base.index.dayofyear.values == dd] < v).mean() * 100) for dd, v in zip(cur.index.dayofyear, cur.values)]
    p50 = np.array(pct[50]); pctn = cur.values / p50[cur.index.dayofyear.values - 1] * 100
    last60 = pd.Series(pctn, index=cur.index)[cur.index > end - pd.Timedelta(days=60)].median()
    pk = pd.Series(pctn, index=cur.index).resample('ME').median()
    return dict(t=cur.index.strftime('%Y-%m-%d').tolist(), v=lst(cur.values, 2), pct=lst(pctn, 1), rank=lst(rank, 0), p50=lst(p50, 2),
                start=int(q.index.min().year), med_rank=float(np.median(rank)), n_low=int((np.array(rank) < 10).sum()), n=len(rank),
                last60=float(last60), last7=float(np.median(pctn[-7:])), before=float(np.median(pctn[-150:-30])), n_half=int((pctn < 50).sum()), wettest=[pk.idxmax().strftime('%B %Y'), float(pk.max())], end=end.strftime('%b %d, %Y'))


def a_air(C):
    gh = C.ext('portland_air.csv'); gh.index = pd.to_datetime(gh.date)
    tav = (gh.tmax + gh.tmin) / 2
    cl = doy_window_stats(tav, (1991, 2020), 7, 0, {'n': np.nanmean})['n']
    end = tav.dropna().index.max(); cur = tav[tav.index > end - pd.Timedelta(days=365)]
    an = pd.Series(cur.values - cl.loc[cur.index.dayofyear].values, index=cur.index).resample('ME').mean().dropna()
    yan = float(np.nanmean(cur.values - cl.loc[cur.index.dayofyear].values)); full = an[an.index >= cur.index.min() + pd.Timedelta(days=27)]
    ri = C.H('ram-island').air_temp_c.resample('D').mean(); ri = ri[ri.index > end - pd.Timedelta(days=365)]
    j = pd.concat([ri, tav], axis=1).dropna()
    return dict(meanan=yan, nwarm=int((full > 0).sum()), nmon=int(len(full)), norm=lst(cl, 2), t=cur.index.strftime('%Y-%m-%d').tolist(), v=lst(cur.values, 2), ri_t=ri.index.strftime('%Y-%m-%d').tolist(), ri=lst(ri.values, 2),
                cold=[k.strftime('%B %Y') for k in [an.idxmin()]][0], coldv=float(an.min()), warm=an.idxmax().strftime('%B %Y'), warmv=float(an.max()),
                r=float(j.corr().iloc[0, 1]), diff=float((j.iloc[:, 0] - j.iloc[:, 1]).mean()), start=cur.index.min().strftime('%Y-%m-%d'))


# =========================================================================== one station
CON = {'M2': 12.4206012, 'S2': 12.0, 'N2': 12.65834751, 'K1': 23.93447213, 'O1': 25.81933871, 'M4': 6.210300601, 'M6': 4.140200401}


def harm_fit(y):
    y = y.dropna(); t = (y.index - pd.Timestamp('2026-01-01')).total_seconds() / 3600
    X = [np.ones(len(t))]
    for P in CON.values():
        X += [np.cos(2 * np.pi / P * t), np.sin(2 * np.pi / P * t)]
    X = np.array(X).T; b, *_ = np.linalg.lstsq(X, y.values, rcond=None); fit = X @ b
    amp = {k: float(np.hypot(b[1 + 2 * i], b[2 + 2 * i])) for i, k in enumerate(CON)}
    r2 = 1 - ((y - fit) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return amp, float(r2), pd.Series(fit, index=y.index)


def a_marsh(C):
    y = C.H('biddeford-pool-marsh').water_level_m.dropna()
    y30 = y[y.index > y.index.max() - pd.Timedelta(days=30)]
    amp, r2, fit = harm_fit(y30)
    seg = y30[y30.index > y30.index.max() - pd.Timedelta(days=8)]
    fs = sorted(glob.glob(os.path.join(ROOT, 'buoys', 'biddeford-pool-marsh', 'data', 'obs', 'obs_*.csv')))
    raw = pd.concat([pd.read_csv(f, index_col=0) for f in fs]).marsh_water_level.dropna()
    raw.index = utc_to_local(raw.index); raw = raw[~raw.index.duplicated()].sort_index().resample('5min').mean().interpolate(limit=3)
    sm = raw.rolling(7, center=True).mean()
    hi, _ = signal.find_peaks(sm.values, distance=100, prominence=0.3); lo, _ = signal.find_peaks(-sm.values, distance=100, prominence=0.3)
    ev = sorted([(i, 'H') for i in hi] + [(i, 'L') for i in lo]); rise, fall = [], []
    for (i, a), (j, b) in zip(ev, ev[1:]):
        if a != b and (j - i) * 5 / 60 < 10:
            (rise if a == 'L' else fall).append((j - i) * 5 / 60)
    return dict(t=seg.index.strftime('%Y-%m-%dT%H:%M').tolist(), obs=lst(seg.values), fit=lst(fit.reindex(seg.index).values), amp=amp, r2=r2,
                rise=float(np.median(rise)), fall=float(np.median(fall)), ntides=len(rise))


def a_tideclock(C):
    jp = C.H('jordan-point').sal_psu
    jp = jp[jp.index > jp.index.max() - pd.Timedelta(days=31)]
    hm = jp.groupby([jp.index.date, jp.index.hour]).mean().unstack().reindex(columns=range(24))
    return dict(dates=[str(d) for d in hm.index], z=[lst(r, 2) for r in hm.values], lo=float(jp.quantile(.02)), hi=float(jp.quantile(.98)))


def a_strat(C):
    ce = C.H('camp-ellis', 'sensors_hourly.csv')
    D = pd.concat([ce.iloc[:, 0].resample('D').mean().rename('t1'), ce.iloc[:, 1].resample('D').mean().rename('t2'), ce.iloc[:, 2].resample('D').mean().rename('t3')], axis=1)
    m = (D.t1 - D.t3).resample('ME').mean().dropna()
    mixed = m[m.abs() < 0.3]
    return dict(t=D.index.strftime('%Y-%m-%d').tolist(), t1=lst(D.t1, 2), t2=lst(D.t2, 2), t3=lst(D.t3, 2),
                maxm=m.idxmax().strftime('%B %Y'), maxd=float(m.max()), mixed=[k.strftime('%b') for k in mixed.index][:6])


def a_soil(C):
    w = C.H('une-363-woods')
    yr = w.soil_t_4.dropna().index.max().year
    if w.soil_t_4[f'{yr}-06-01':f'{yr}-09-15'].count() < 24 * 40:
        yr -= 1
    w = w[f'{yr}-06-01':f'{yr}-09-15']
    t = (w.index - pd.Timestamp('2026-01-01')).total_seconds() / 3600; om = 2 * np.pi / 24
    res = []
    for d in [4, 10, 20, 30, 40, 45]:
        y = w[f'soil_t_{d}']; yy = y - y.rolling(24, center=True).mean(); m = yy.notna().values
        X = np.c_[np.cos(om * t[m]), np.sin(om * t[m])]; b, *_ = np.linalg.lstsq(X, yy[m].values, rcond=None)
        res.append((d, float(np.hypot(*b)), float(np.degrees(np.arctan2(b[1], b[0])) / 360 * 24 % 24)))
    z = np.array([r[0] for r in res[:4]]) / 100; A = np.array([r[1] for r in res[:4]]); P = np.array([r[2] for r in res[:4]])
    s1 = stats.linregress(z, np.log(A)).slope; damp_a = -1 / s1
    lag_h_per_m = np.polyfit(z, np.unwrap(P * 2 * np.pi / 24) * 24 / (2 * np.pi), 1)[0]
    damp_p = 1 / (lag_h_per_m * 2 * np.pi / 24)
    kappa = damp_a ** 2 * (2 * np.pi / 86400) / 2
    wk = w[f'{yr}-07-15':f'{yr}-07-21']
    dev = {}
    for dd in [4, 10, 20, 30, 40, 45]:
        col = w[f'soil_t_{dd}']; dv = (col - col.rolling(24, center=True, min_periods=12).mean())[f'{yr}-07-15':f'{yr}-07-21']
        dev[dd] = lst(dv, 3)
    return dict(depth=[r[0] for r in res], amp=[r[1] for r in res], peak=[r[2] for r in res], damp_a=damp_a, damp_p=damp_p, kappa=kappa,
                lag10=lag_h_per_m / 10, year=yr, dev=dict(depths=[4, 10, 20, 30, 40, 45], z=[dev[k] for k in [4, 10, 20, 30, 40, 45]]), wk=dict(t=wk.index.strftime('%Y-%m-%dT%H:%M').tolist(), **{f'd{d}': lst(wk[f'soil_t_{d}'], 2) for d in [4, 10, 20, 45]}))


def a_headlines(C, surge):
    out = {}
    ce = C.H('camp-ellis', 'sensors_hourly.csv').iloc[:, 0].dropna()
    ce = ce[ce.index > ce.index.max() - pd.Timedelta(days=365)]
    dm = ce.resample('D').mean()
    sw = dm[dm >= 18.3]
    out['swim'] = int(len(sw)); out['swim_first'] = sw.index.min().strftime('%b %d') if len(sw) else ''; out['swim_last'] = sw.index.max().strftime('%b %d') if len(sw) else ''
    out['lob'] = int((ce > 20).sum())
    out['lob_month'] = ce[ce > 20].groupby(ce[ce > 20].index.month).size().idxmax() if (ce > 20).any() else None
    a = C.H('une-363-woods').air_temp_c.resample('D').agg(['min', 'max']).dropna()
    yr = a.index.max().year - (a.index.max().month < 11); aa = a[f'{yr}-04-01':f'{yr}-10-31']      # the last full growing season
    out['gdd'] = float(((aa['min'] + aa['max']) / 2 - 10).clip(lower=0).sum()); out['gdd_year'] = yr
    gp = C.H('great-pond').do_mgl.dropna(); gm = gp.groupby(gp.index.to_period('M')).apply(lambda x: (x < 2).mean() * 100)
    out['gp_low'] = float(gm.max()); out['gp_month'] = gm.idxmax().strftime('%B %Y'); out['gp_max'] = float(gp.max())
    hs = C.H('camp-ellis').hs.dropna(); hs = hs[hs.index > hs.index.max() - pd.Timedelta(days=365)]
    out['wave'] = float(hs.max()); out['wave_t'] = hs.idxmax().strftime('%b %d, %Y')
    ce_w = C.H('camp-ellis')[['hs', 'tp']].dropna(); ce_w = ce_w[ce_w.index > ce_w.index.max() - pd.Timedelta(days=365)]
    out['hs_med'] = float(ce_w.hs.median()); out['swell_pct'] = float((ce_w.tp >= 9).mean() * 100)   # long swell: crests 9 s or more apart
    fd = pd.read_csv(os.path.join(EXT, 'portland_daymax.csv'), parse_dates=['date']).set_index('date').max_m
    out['flood'] = int((fd[fd.index > fd.index.max() - pd.Timedelta(days=365)] >= 12 * .3048).sum())
    out['hw'] = surge['hw']; out['hw_t'] = surge['hw_t']; out['hw_storm'] = surge['hw_storm']
    return out


def a_wrose(C):
    w = C.H('ram-island')[['wind_ms', 'wind_dir']].dropna()
    b = ((w.wind_dir + 11.25) % 360 // 22.5).astype(int)
    cls = pd.cut(w.wind_ms, [0, 3, 6, 9, 99], labels=['0–3', '3–6', '6–9', '9+'], include_lowest=True)
    rose = pd.crosstab(b, cls).reindex(range(16), fill_value=0) / len(w) * 100
    tot = rose.sum(axis=1)
    return dict(rose={c: lst(rose[c], 2) for c in rose.columns}, top=[int(i) for i in tot.sort_values(ascending=False).index[:3]],
                east=float(tot.loc[[2, 3, 4, 5]].sum()), start=w.index.min().strftime('%b %Y'))


def a_chl(C):
    out = {}
    for s, n in [('wood-island', 'Wood Island'), ('jordan-point', 'Jordan Point')]:
        d = C.H(s)[['chl_ugl', 'sal_psu']].dropna()
        d = d[d.index > d.index.max() - pd.Timedelta(days=60)]
        gq = d.chl_ugl.groupby(d.index.hour)
        night = d[(d.index.hour >= 22) | (d.index.hour <= 4)]
        nk = night.chl_ugl.groupby((night.index - pd.Timedelta(hours=6)).date).median()
        day = d[(d.index.hour >= 10) & (d.index.hour <= 14)].chl_ugl.median()
        cls = pd.cut(nk, [0, 5, 20, 60, 1e9], labels=['low', 'medium', 'high', 'very high']).value_counts().reindex(['low', 'medium', 'high', 'very high']).fillna(0)
        bins = night.groupby(pd.cut(night.sal_psu, [0, 15, 20, 25, 30, 40])).chl_ugl.median()
        H = C.H(s)[['chl_ugl', 'sal_psu']].dropna(); H = H[(H.index.hour >= 22) | (H.index.hour <= 4)]      # every night on record, for the salinity comparison
        bins = H.groupby(pd.cut(H.sal_psu, [0, 15, 20, 25, 30, 40])).chl_ugl.median(); nb = H.groupby(pd.cut(H.sal_psu, [0, 15, 20, 25, 30, 40])).size()
        gs = [x for _, x in H.groupby((H.index - pd.Timedelta(hours=6)).date) if x.sal_psu.max() - x.sal_psu.min() > 4 and len(x) >= 5]
        up = sum(x.chl_ugl.corr(x.sal_psu, method='spearman') > 0 for x in gs)
        out[n] = dict(up=int(up), nup=len(gs), nb=[int(v) for v in nb.values], hstart=H.index.min().strftime('%b %-d, %Y'), h_med=lst(gq.median(), 2), h_q1=lst(gq.quantile(.25), 2), h_q3=lst(gq.quantile(.75), 2), ratio=float(day / night.chl_ugl.median()),
                      night=dict(t=[str(x) for x in nk.index], v=lst(nk.values, 2)), cls=[int(x) for x in cls.values], nn=int(len(nk)),
                      sc=dict(s=lst(H.sal_psu, 2), c=lst(H.chl_ugl, 2)), r=float(H[['chl_ugl', 'sal_psu']].corr(method='spearman').iloc[0, 1]),
                      bins=[None if pd.isna(v) else float(v) for v in bins.values], start=d.index.min().strftime('%b %d'), end=d.index.max().strftime('%b %d'))
    return out


# =========================================================================== compare
def block_boot(x, L=14, B=4000, seed=0):
    """Averages of a daily series resampled in two-week blocks, so days that are alike stay together."""
    rng = np.random.default_rng(seed); x = np.asarray(x); n = len(x); k = int(np.ceil(n / L))
    idx = (rng.integers(0, n, (B, k))[:, :, None] + np.arange(L)) % n
    return x[idx.reshape(B, -1)[:, :n]].mean(1)


def a_anova(C):
    """How different are the water-quality buoys, two at a time, on days when all four reported?"""
    out = {}
    for v in ['sal_psu', 'temp_c', 'do_mgl']:
        D = pd.DataFrame({n: C.H(s)[v].resample('D').mean() for s, n in SONDES.items()}).dropna().iloc[1:-1]
        names, pairs = list(D.columns), []
        for i in range(4):
            for j in range(i + 1, 4):
                dd = (D[names[i]] - D[names[j]]).values
                lo, hi = np.percentile(block_boot(dd), [100 * .05 / 12, 100 - 100 * .05 / 12])      # 95% for all six pairs together
                pairs.append([names[i], names[j], float(dd.mean()), float(lo), float(hi), float(max((dd > 0).mean(), (dd < 0).mean()) * 100)])
        out[v] = dict(n=len(D), pairs=pairs, means={c: float(D[c].mean()) for c in D}, lowest={c: float((D.idxmin(axis=1) == c).mean() * 100) for c in D},
                      start=D.index.min().strftime('%b %-d'), end=D.index.max().strftime('%b %-d, %Y'))
    return out


def a_rain(C):
    jp = C.H('jordan-point').sal_psu
    d0 = jp.dropna().index.min().normalize() + pd.Timedelta(days=1)
    rain = C.H('ram-island').rain_mm.resample('D').sum()[d0:]
    qa = C.ext('saco_daily.csv'); qa.index = pd.to_datetime(qa.date); qa = qa.q_cfs * 0.0283168; q = qa[d0:]
    jd = jp.resample('D').mean()[d0:]
    tide = tide_jp()
    tr = (tide.rolling(25, center=True, min_periods=22).max() - tide.rolling(25, center=True, min_periods=22).min()).resample('D').mean()
    j = pd.concat([jd.rename('S'), q.rename('Q'), tr.rename('TR')], axis=1).dropna(); lq = np.log(j.Q)
    def r2(X):
        X = np.c_[np.ones(len(j)), X]; b = np.linalg.lstsq(X, j.S, rcond=None)[0]; return float((1 - ((j.S - X @ b) ** 2).sum() / ((j.S - j.S.mean()) ** 2).sum()) * 100), b
    r_river, _ = r2(lq); r_both, b = r2(np.c_[lq, j.TR])
    rall = C.H('ram-island').rain_mm.resample('D').sum(min_count=12); dq = np.log(qa).diff().reindex(rall.index)
    lag = {k: float(dq.corr(rall.shift(k))) for k in range(5)}
    wk = rain.rolling(7).sum(); wend = wk.idxmax(); wstart = wend - pd.Timedelta(days=6)
    before = jd[:wstart].tail(3).mean(); low = jd[wstart:wend + pd.Timedelta(days=3)]
    sw = (jp.rolling(13, center=True).max() - jp.rolling(13, center=True).min()).median()
    return dict(t=[str(d.date()) for d in rain.index], rain=lst(rain.values, 1), qt=[str(d.date()) for d in q.index], q=lst(q.values, 2), n=int(len(j)),
                st=[str(d.date()) for d in jd.index], s=lst(jd.values, 2), wet=float(wk.max()), wet_start=wstart.strftime('%b %-d'), wet_end=wend.strftime('%b %-d'),
                before=float(before), low=float(low.min()), low_t=low.idxmin().strftime('%b %-d'), start=d0.strftime('%b %-d, %Y'),
                rs_q=float(j.S.corr(j.Q, method='spearman')), r_river=r_river, r_both=r_both, halve=float(b[1] * np.log(2)), bt=float(b[2]), lag=int(max(lag, key=lag.get)), swing=float(sw),
                qrise=float(q[wstart:wend + pd.Timedelta(days=3)].max() / q[:wstart].tail(3).mean()))


def tide_jp():
    fs = sorted(glob.glob(os.path.join(ROOT, 'buoys', 'jordan-point', 'data', 'tide', 'tide_*.csv')))
    t = pd.concat([pd.read_csv(f, index_col=0) for f in fs]).water_level_m
    t.index = utc_to_local(t.index)
    t = t[~t.index.duplicated()].sort_index()
    return t.resample('h').mean().interpolate(limit=2)      # the feed went from hourly to 6-minute readings on Dec 14, 2026: every window below counts hours


def a_radar(C):
    r = pd.read_csv(os.path.join(ROOT, 'buoys', 'ram-island-radar', 'data', 'collects.csv'))
    r = r[r.status == 'ok']; r.index = utc_to_local(r.time_utc)
    rh = r[['sparkle_ring_pct', 'n_tracks']].resample('h').mean()
    j = pd.concat([rh, C.H('ram-island').wind_ms, C.H('camp-ellis').wspd], axis=1)
    jj = j[['sparkle_ring_pct', 'wind_ms']].dropna()
    jw = j[['sparkle_ring_pct', 'wspd']].dropna()
    t = r.n_tracks.dropna(); we = t.groupby(t.index.dayofweek >= 5).mean()
    return dict(n=len(jj), r=float(jj.corr().iloc[0, 1]), rs=float(stats.spearmanr(jj.iloc[:, 0], jj.iloc[:, 1])[0]), rw=float(jw.corr().iloc[0, 1]),
                x=lst(jj.wind_ms, 2), y=lst(jj.sparkle_ring_pct, 2), weekend=float(we.get(True, np.nan)), weekday=float(we.get(False, np.nan)))


# =========================================================================== physics
def waves_ce(C):
    d = C.H('camp-ellis')[['hs', 'tp', 'dm']].dropna()
    p = os.path.join(C.site, 'camp-ellis', 'data', 'away.json')
    for a, b in (json.load(open(p)) if os.path.exists(p) else []):      # dragged up to a mile from its spot, in different water
        d = d[(d.index < pd.Timestamp(a)) | (d.index > pd.Timestamp(b))]
    return d[d.tp > 2]


def drift(d, normal, h1=12.0, gam=0.78, s=2.65, n=0.4, K=0.39, mb=0.02, D50=0.0002):
    Hs, T, Dm = d.hs.values, d.tp.values, d.dm.values
    def ccg(T, h):
        k = kvec(T, h); c = 2 * np.pi / T / k; return c, 0.5 * (1 + 2 * k * h / np.sinh(2 * k * h)) * c
    c1, cg1 = ccg(T, np.full(len(T), h1))
    a1 = ((Dm - normal + 180) % 360) - 180; ok = np.abs(a1) < 85
    sa = np.sin(np.radians(a1)) / c1
    Hb = np.zeros(len(T)); ab = np.zeros(len(T)); done = ~ok
    for hb in np.arange(h1, 0.2, -0.05):
        c, cg = ccg(T, np.full(len(T), hb)); a = np.degrees(np.arcsin(np.clip(sa * c, -1, 1)))
        H = Hs * np.sqrt(cg1 / cg) * np.sqrt(np.abs(np.cos(np.radians(a1))) / np.cos(np.radians(a)))
        hit = (~done) & (H >= gam * hb); Hb[hit] = H[hit]; ab[hit] = a[hit]; done |= hit
        if done.all():
            break
    qc = -K * np.sqrt(g) * Hb ** 2.5 * np.sin(np.radians(2 * ab)) / (16 * np.sqrt(gam) * (s - 1) * (1 - n)) * 3600
    qk = -2.27 * Hb ** 2 * T ** 1.5 * mb ** 0.75 * D50 ** -0.25 * np.sign(ab) * np.abs(np.sin(np.radians(2 * ab))) ** 0.6 / ((s - 1) * 1000 * (1 - n)) * 3600
    return pd.Series(qc, index=d.index), pd.Series(qk, index=d.index)


def spots(C, d, inn):
    """The Camp Ellis buoy has sat in a few spots, and the same swell reads a different direction from each (waves bend around Ram Island and the ledges).
    Work out how much, by matching long swell against the Biddeford Pool buoy, then redo the sand estimate as if the buoy had sat in each spot all along."""
    P = json.load(open(os.path.join(ROOT, 'buoys', 'camp-ellis', 'site.json'))).get('wave_positions') or []
    if len(P) < 2:
        return None
    t = [pd.Timestamp(p['from']) for p in P]; k = np.searchsorted(pd.DatetimeIndex(t), d.index, side='right') - 1; k = np.clip(k, 0, len(P) - 1)
    b = C.H('biddeford-pool').dm.reindex(d.index).values; sw = (d.tp.between(8, 15) & (d.hs > .3)).values & (b > 140) & (b < 160)
    cm = lambda a: float((SHORE_NORMAL + np.median((a - SHORE_NORMAL + 540) % 360 - 180)) % 360)  # noqa: E731
    ref = [cm(d.dm.values[sw & (k == i)]) if (sw & (k == i)).sum() >= 40 else np.nan for i in range(len(P))]
    if not np.isfinite(ref).all():
        return None
    E = (d.hs ** 2 * d.tp).values; yrs = (d.index.max() - d.index.min()).days / 365.25; out = []
    for i in range(len(P)):
        m = k == i; rel = ((d.dm.values - SHORE_NORMAL + 540) % 360) - 180; near = m & (np.abs(rel) < 90)
        x = d.assign(dm=(d.dm.values - np.array(ref)[k] + ref[i]) % 360); q = -drift(x, SHORE_NORMAL)[1]
        out.append(dict(what=P[i]['what'], start=f'{t[i]:%b %-d, %Y}', swell=ref[i], n=int(m.sum()), north=float(E[near & (rel > 0)].sum() / E[near].sum() * 100), rate=float(q.sum() / yrs), storm=float(q[inn].abs().sum() / q.abs().sum() * 100)))
    return out


def a_drift(C):
    """Potential longshore transport at Camp Ellis. Internally + = toward the north; results are reported in the net direction."""
    d = waves_ce(C); years = (d.index.max() - d.index.min()).days / 365.25
    sens = []
    for nm in range(50, 111, 5):
        qc, qk = drift(d, nm); sens.append([nm, float(-qc.sum() / years), float(-qk.sum() / years)])     # + = north
    qc, qk = drift(d, SHORE_NORMAL)
    QC, QK = -qc, -qk
    north = QK.sum() > 0
    sgn = 1 if north else -1
    DK, DC = QK * sgn, QC * sgn                       # + = the net direction
    st = storms_ce(C)
    inn = pd.Series(False, index=DK.index); rows = []
    for _, r in st.iterrows():
        m = (DK.index >= r.start) & (DK.index <= r.end); inn |= m
        rows.append([r.start.strftime('%b %d, %Y'), float(DK[m].sum() / 1000), float(r.peak_hs)])
    rows.sort(key=lambda x: -x[1])
    sp = spots(C, d, inn.values)
    E = d.hs ** 2 * d.tp; b = ((d.dm + 11.25) % 360 // 22.5).astype(int)
    w10 = E.groupby(((d.dm - SHORE_NORMAL) // 10).astype(int) % 36).sum() / E.sum() * 100      # 10-degree wedges that start at the beach's own straight-on direction, so none straddles it
    erose = (E.groupby(b).sum() / E.sum() * 100).reindex(range(16), fill_value=0)
    rel = ((d.dm - SHORE_NORMAL + 540) % 360) - 180          # > 0: waves from south of straight-on -> push north
    north_share = float(E[(rel > 0) & (rel < 90)].sum() / E[(rel.abs() < 90)].sum() * 100)
    top2 = erose.sort_values(ascending=False).index[:2]
    mw = DK.clip(lower=0).resample('ME').sum() / 1000; ma = DK.clip(upper=0).resample('ME').sum() / 1000
    cK = DK.cumsum().resample('6h').last().ffill(); cC = DC.cumsum().resample('6h').last().ffill()
    tot = float(DK.sum() / 1000)
    summer = float(mw[mw.index.month.isin([6, 7, 8])].sum()); feb = float(mw[mw.index.month == 2].sum()) if (mw.index.month == 2).any() else np.nan
    flip = None
    for (a1, _, k1), (a2, _, k2) in zip(sens, sens[1:]):
        if k1 * k2 < 0:
            flip = a1 + (a2 - a1) * k1 / (k1 - k2)
    mean_dir = float(np.degrees(np.arctan2((E * np.sin(np.radians(d.dm))).sum(), (E * np.cos(np.radians(d.dm))).sum())) % 360)
    return dict(near10=float(E[(((d.dm - SHORE_NORMAL + 540) % 360) - 180).abs() < 10].sum() / E.sum() * 100), spots=sp, fine=dict(th=[float((SHORE_NORMAL + 10 * i + 5) % 360) for i in w10.index], r=lst(w10, 2), north=[bool(i < 9 or i >= 27) and bool(i < 9) for i in w10.index]), sens=sens, erose=lst(erose, 2), net_dir='north' if north else 'south', other_dir='south' if north else 'north',
                with_share=north_share if north else 100 - north_share, top_dirs=[int(i) for i in top2], flip=flip, mean_dir=mean_dir,
                cum=dict(t=cK.index.strftime('%Y-%m-%dT%H:%M').tolist(), k=lst(cK / 1000, 2), c=lst(cC / 1000, 2)),
                storms=[[r.start.strftime('%Y-%m-%dT%H:%M'), r.end.strftime('%Y-%m-%dT%H:%M')] for _, r in st.iterrows()],
                ranking=rows, total=tot, nonstorm=float(tot - sum(r[1] for r in rows)), storm_share_k=float(DK[inn].abs().sum() / DK.abs().sum() * 100),
                storm_share_c=float(DC[inn].abs().sum() / DC.abs().sum() * 100), storm_hours=float(inn.mean() * 100), nstorms=len(st),
                month=dict(m=[x.strftime('%Y-%m') for x in mw.index], w=lst(mw, 2), a=lst(ma, 3)), busiest=mw.idxmax().strftime('%B %Y'),
                against_frac=float(-DK.clip(upper=0).sum() / DK.abs().sum() * 100), summer=summer, feb=feb, years=years, start=d.index.min().strftime('%b %Y'),
                k_here=float(DK.sum() / years), c_here=float(DC.sum() / years))


def a_shields(C, D50=0.0002, s=2.65, nu=1.36e-6):
    d = waves_ce(C); Hs, T = d.hs.values, d.tp.values; h = 11.3 + 1.4
    k = kvec(T, np.full(len(T), h)); ub = np.pi * Hs / (T * np.sinh(k * h)); A = ub * T / (2 * np.pi)
    Ds = D50 * (g * (s - 1) / nu ** 2) ** (1 / 3); thcr = 0.3 / (1 + 1.2 * Ds) + 0.055 * (1 - np.exp(-0.02 * Ds))
    fw = 1.39 * (A / (2.5 * D50 / 30)) ** -0.52; th = pd.Series(0.5 * fw * ub ** 2 / ((s - 1) * g * D50), index=d.index)
    dm = th.resample('D').max(); mo = (th > thcr).resample('ME').mean() * 100
    mv = th > thcr; nh = mv.resample('ME').size(); mo = mo[nh >= 15 * 24]      # a month needs half its hours to get a bar
    yr1 = mv[mv.index > mv.index.max() - pd.Timedelta(days=365)]; sea = {k: float(yr1[yr1.index.month.isin(ms)].mean() * 100) for k, ms in (('Winter', (12, 1, 2)), ('Spring', (3, 4, 5)), ('Summer', (6, 7, 8)), ('Fall', (9, 10, 11)))}
    win, summ = sea['Winter'], sea['Summer']
    return dict(month=dict(m=[x.strftime('%Y-%m') for x in mo.index], pct=lst(mo, 1)), t=dm.index.strftime('%Y-%m-%d').tolist(), v=lst(dm, 4), cr=thcr, move=float((th > thcr).mean() * 100), sheet=float((th > 0.8).mean() * 100),
                winter=float(win), summer=float(summ), sea=sea, topv=float(mo.max()), top=[k.strftime('%B %Y') for k in mo.sort_values(ascending=False).index[:2]])


def a_currents(C):
    ce = C.H('camp-ellis', 'sensors_hourly.csv'); sp = ce.iloc[:, 5]; dr = (ce.iloc[:, 6] + DECLINATION) % 360
    u = sp * np.sin(np.radians(dr)); v = sp * np.cos(np.radians(dr)); ok = u.notna() & v.notna(); u, v = u[ok], v[ok]
    x = (u * 3600).cumsum() / 1000; y = (v * 3600).cumsum() / 1000
    xs = x.resample('D').last(); ys = y.resample('D').last()
    b = ((dr.dropna() + 11.25) % 360 // 22.5).astype(int)
    Cv = np.cov(np.c_[u, v].T); w, V = np.linalg.eigh(Cv); axis = float(np.degrees(np.arctan2(V[0, 1], V[1, 1])) % 180)
    ri = C.H('ram-island'); wu = (-ri.wind_ms * np.sin(np.radians(ri.wind_dir))).resample('D').mean(); wv = (-ri.wind_ms * np.cos(np.radians(ri.wind_dir))).resample('D').mean()
    a = np.radians(20); cal = u.resample('D').mean() * np.sin(a) + v.resample('D').mean() * np.cos(a); wal = wu * np.sin(a) + wv * np.cos(a)
    j = pd.concat([cal, wal], axis=1).dropna()
    return dict(t=xs.index.strftime('%Y-%m-%d').tolist(), x=lst(xs, 2), y=lst(ys, 2), rose=np.bincount(b, minlength=16).tolist(),
                speed=float(np.hypot(u.mean(), v.mean())), dir=float(np.degrees(np.arctan2(u.mean(), v.mean())) % 360), mean_speed=float(sp.mean()), axis=axis,
                km=float(np.hypot(xs.iloc[-1], ys.iloc[-1])), days=len(xs), cw=dict(t=j.index.strftime('%Y-%m-%d').tolist(), c=lst(j.iloc[:, 0] * 100, 2), w=lst(j.iloc[:, 1], 2)),
                r_wind=float(j.corr().iloc[0, 1]))


def godin(x):
    return x.rolling(24, center=True).mean().rolling(24, center=True).mean().rolling(25, center=True).mean()


SWING_Q = 59.465      # m³/s (about 2,100 cfs): above this the river keeps nearly all the salt away from Jordan Point, so a tide has little salt to move


def a_ode(C):
    jp = C.H('jordan-point').sal_psu.interpolate(limit=3)
    jp = jp[jp.index > jp.index.max() - pd.Timedelta(days=365)]
    Sd = godin(jp).resample('6h').mean().dropna()
    q = C.ext('saco_daily.csv'); q.index = pd.to_datetime(q.date); Q = q.q_cfs * 0.0283168
    tide = tide_jp(); TR = tide.rolling(25, center=True, min_periods=22).max() - tide.rolling(25, center=True, min_periods=22).min()
    tt = ((Sd.index - Sd.index[0]).total_seconds() / 86400).values
    LQ = np.log(Q).resample('6h').interpolate().reindex(Sd.index, method='nearest').values; TRh = TR.resample('6h').mean().reindex(Sd.index, method='nearest').interpolate().bfill().ffill()
    L0, TR0 = float(LQ.mean()), float(TRh.mean())
    def sim(p):
        tau, Seq, bq, bt = p; f = np.maximum(Seq + bq * (LQ - L0) + bt * (TRh.values - TR0), 0); S = np.empty(len(f)); S[0] = Sd.iloc[0]
        for i in range(1, len(f)):
            S[i] = f[i] + (S[i - 1] - f[i]) * np.exp(-(tt[i] - tt[i - 1]) / tau)
        return S
    fit = lambda n: optimize.least_squares(lambda p: (sim(p) - Sd.values)[:n], [1, float(Sd.mean()), -7, 3], bounds=([0.05, 1, -30, -30], [30, 35, 20, 30]))  # noqa: E731
    r = fit(len(Sd)); res = r.fun; r1, infl = ar1_infl(res)
    cov = np.linalg.inv(r.jac.T @ r.jac) * (res ** 2).sum() / (len(res) - 4); se = np.sqrt(np.diag(cov)) * infl
    R2 = 1 - (res ** 2).sum() / ((Sd - Sd.mean()) ** 2).sum()
    # the fair test: fit on all but the last month, then predict that month from the river and the tide alone
    nt = int((Sd.index <= Sd.index[-1] - pd.Timedelta(days=30)).sum()); e = sim(fit(nt).x)[nt:] - Sd.values[nt:]
    jr = jp.resample('h').mean()
    rng = jp.rolling(13, center=True).max() - jp.rolling(13, center=True).min()
    jj = pd.concat([TR.resample('D').mean().rename('tr'), rng.resample('D').mean().rename('sr'), Q.rename('q')], axis=1).dropna()
    ok = jj[jj.q < SWING_Q]; lr = stats.linregress(ok.tr, ok.sr)
    qd = Q[Sd.index.min().normalize():]
    return dict(t=Sd.index.strftime('%Y-%m-%dT%H:%M').tolist(), obs=lst(Sd, 2), mod=lst(sim(r.x), 2), tr=lst(TRh, 3),
                rawt=jr.index.strftime('%Y-%m-%dT%H:%M').tolist(), raw=lst(jr, 2), qd=dict(t=qd.index.strftime('%Y-%m-%d').tolist(), v=lst(qd, 2)),
                par=dict(tau=r.x[0], Seq=r.x[1], bq=r.x[2], bt=r.x[3], se=se.tolist(), R2=float(R2), rmse=float(np.sqrt((res ** 2).mean())), Q0=float(np.exp(L0)), TR0=TR0, r1=float(r1), infl=float(infl)),
                test=dict(rmse=float(np.sqrt((e ** 2).mean())), last=float(np.sqrt(((Sd.values[nt:] - Sd.values[nt - 1]) ** 2).mean())), start=Sd.index[nt].strftime('%b %-d'), t=Sd.index[nt].strftime('%Y-%m-%dT%H:%M')),
                corr_qtr=float(np.corrcoef(LQ, TRh)[0, 1]), days=int(round(tt[-1])),
                sc=dict(tr=lst(jj.tr, 3), sr=lst(jj.sr, 2), d=jj.index.strftime('%b %d').tolist(), ok=[bool(x < SWING_Q) for x in jj.q]), qcap=SWING_Q, slope=lr.slope, inter=lr.intercept, r_sc=lr.rvalue, n_sc=len(ok), med_swing=float(rng[Q.resample('h').ffill().reindex(rng.index, method='ffill') < SWING_Q].median()),
                S_mean=float(jp.mean()), S_low=float(jp[Q.resample('h').ffill().reindex(jp.index, method='ffill') < SWING_Q].mean()), Q30=float(Q[Sd.index.min().normalize():].median()),
                S_ocean=float(C.H('wood-island').sal_psu.quantile(.9)))


def a_coast(C):
    """Saco Bay coastline (OpenStreetMap) plus each water-quality buoy's recent average salinity, for the map."""
    co = json.load(open(os.path.join(EXT, 'saco_coast.json')))
    pos = {'wood-island': ((43.455593, -70.317699), 'bottom center'), 'jordan-point': ((43.460893, -70.389691), 'bottom left'),
           'old-orchard-beach': ((43.497213, -70.379113), 'top right'), 'goose-rocks-beach': ((43.396733, -70.402301), 'bottom right')}
    buoys = []
    for slug, name in SONDES.items():
        h = C.H(slug); end = h.sal_psu.dropna().index.max()
        m30 = lambda col: (lambda x: float(x[x.index > end - pd.Timedelta(days=30)].mean()) if len(x) else None)(h[col].dropna()) if col in h else None
        (lat, lon), tp = pos[slug]
        buoys.append(dict(name=name, lat=lat, lon=lon, sal=m30('sal_psu'), tmp=m30('temp_c'), do=m30('do_mgl'), pos=tp))
    return dict(lines=co['lines'], buoys=buoys, source=co['source'])


def a_events(C):
    return json.load(open(os.path.join(HERE, 'events.json')))


def a_flood(C):
    """Days per year when Portland's highest water reached Portland Pier's flooding level (12 ft MLLW)."""
    d = pd.read_csv(os.path.join(EXT, 'portland_daymax.csv'), parse_dates=['date']).set_index('date').max_m
    thr = 12.0 * 0.3048
    g = d.groupby(d.index.year); n = g.count(); days = g.apply(lambda x: int((x >= thr).sum()))
    ok = n >= 330
    yrs = days[ok]
    dec = yrs.groupby((yrs.index // 10) * 10).mean()
    first = yrs[yrs.index < 1950].mean(); last = yrs[yrs.index >= yrs.index.max() - 9].mean()
    return dict(yr=yrs.index.tolist(), days=yrs.values.tolist(), dec=[[int(k), float(v)] for k, v in dec.items()], thr=thr,
                first=float(first), last=float(last), last_span=[int(yrs.index.max() - 9), int(yrs.index.max())], max=[int(yrs.idxmax()), int(yrs.max())],
                start=int(yrs.index.min()), partial=[int(y) for y in days.index[~ok]])


def a_seis(C):
    """The Ram Island seismometer for the storybook: how still the island is when the waves are small (under 2 ft), how hard it shook in the
    stormiest day so far (and how big the waves were), the ocean hum, and the most striking earthquake it has checked."""
    import glob
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fs = sorted(glob.glob(os.path.join(ROOT, 'buoys', 'ram-island-seismometer', 'data', 'shake', 'shake_*.csv')))
    sh = pd.concat([pd.read_csv(f) for f in fs]) if fs else pd.DataFrame()
    if len(sh) < 6 * 24 * 3:
        raise ValueError('not enough seismometer readings yet')
    sh.index = utc_to_local(sh.pop('time_utc')); sh = sh.sort_index()
    day = sh['rumble'].resample('D').agg(['median', 'max', 'count']); day = day[day['count'] >= 72]
    sd = day['max'].idxmax(); peak = float(day.loc[sd, 'max'])
    w = C.H('camp-ellis')['hs']
    small = sh[['rumble']].resample('1h').mean().join(w, how='inner').dropna()
    small = small.loc[small.hs < .6096, 'rumble']
    if len(small) < 6:
        raise ValueError('not enough hours with small waves yet')
    calm = float(small.median())
    wave = float(w[sd:sd + pd.Timedelta(days=1)].max())
    q = pd.read_csv(os.path.join(ROOT, 'buoys', 'ram-island-seismometer', 'data', 'quakes.csv'))
    quake = None
    if len(q):
        q['t'] = pd.to_datetime(q['time_utc'], utc=True); q['a'] = pd.to_datetime(q['arrival_utc'], utc=True)
        felt = q[q['felt'].isin(['clear', 'faint'])]
        pick = (felt if len(felt) else q).sort_values(['mag', 'dist_km'], ascending=[False, False]).iloc[0]
        quake = dict(mag=float(pick['mag']), place=str(pick['place']), dist=float(pick['dist_km']), mins=float((pick['a'] - pick['t']).total_seconds() / 60),
                     day=utc_to_local(pd.DatetimeIndex([pick['t']]))[0].strftime('%b %-d'), felt=str(pick['felt']), n=int(len(q)), nfelt=int(len(felt)))
    return dict(calm=calm, peak=peak, ratio=peak / calm, storm_day=sd.strftime('%b %-d'), storm_iso=sd.strftime('%Y-%m-%d'), wave=wave,
                hum=float(sh['hum'].median()), days=int(len(day)), start=sh.index.min().strftime('%b %-d, %Y'), quake=quake)



def reach_stats(site):
    """Salinity at each water-quality buoy on days when the Saco River ran low (lowest third) and high (highest third)."""
    names = {'jordan-point': 'Jordan Point', 'wood-island': 'Wood Island', 'old-orchard-beach': 'Old Orchard Beach', 'goose-rocks-beach': 'Goose Rocks Beach'}
    d = pd.concat({n: pd.read_csv(os.path.join(site, k, 'data', 'daily.csv'), parse_dates=['date']).set_index('date').sal_psu_mean for k, n in names.items()}, axis=1)
    q = pd.read_csv(os.path.join(EXT, 'saco_daily.csv'), parse_dates=['date']).set_index('date').q_cfs * 0.0283168
    j = d.join(q.rename('q')); j = j[j.q.notna() & d.notna().any(axis=1).reindex(j.index)]
    lo, hi = j.q.quantile(1 / 3), j.q.quantile(2 / 3)
    buoys = []
    for n in names.values():
        a, b = j[n][j.q <= lo].dropna(), j[n][j.q >= hi].dropna()
        if len(a) >= 10 and len(b) >= 10:
            buoys.append(dict(n=n, low=float(a.median()), high=float(b.median()), d=float(b.median() - a.median()), rho=float(j[[n, 'q']].dropna().corr(method='spearman').iloc[0, 1]), days=int(j[n].notna().sum())))
    return j, lo, hi, buoys


def s_names(buoys):
    return [b['n'] for b in buoys]


def a_reach(C):
    j, lo, hi, buoys = reach_stats(C.site)
    fl = j[j.q > 200]; flood = {n: float(fl[n].median()) for n in s_names(buoys)} if len(fl) >= 3 else {}      # days over about 7,000 cfs
    return dict(flood=flood, nflood=int(len(fl)), flood_span=[fl.index.min().strftime('%b %-d'), fl.index.max().strftime('%b %-d, %Y')] if len(fl) else None, t=[str(x.date()) for x in j.index], q=lst(j.q, 2), s={b['n']: lst(j[b['n']], 2) for b in buoys}, lo=float(lo), hi=float(hi), buoys=buoys, days=int(len(j)),
                start=j.index.min().strftime('%b %-d, %Y'), end=j.index.max().strftime('%b %-d, %Y'))


def a_seisw(C):
    """Ram Island's surf rumble against the waves at the Camp Ellis buoy, hour by hour."""
    fs = sorted(glob.glob(os.path.join(ROOT, 'buoys', 'ram-island-seismometer', 'data', 'shake', 'shake_*.csv')))
    sh = pd.concat([pd.read_csv(f) for f in fs]); sh.index = utc_to_local(sh.pop('time_utc'))
    h = sh.sort_index()[['rumble']].resample('1h').mean().join(C.H('camp-ellis')[['hs']], how='inner').dropna()
    if len(h) < 150:
        raise ValueError('not enough seismometer hours yet')
    bins = [(0, .6096), (.6096, 1.2192), (1.2192, 2.4384), (2.4384, 99)]
    typ = [dict(a=a, b=min(b, float(h.hs.max())), r=float(h.rumble[(h.hs >= a) & (h.hs < b)].median()), n=int(((h.hs >= a) & (h.hs < b)).sum())) for a, b in bins if ((h.hs >= a) & (h.hs < b)).sum() >= 6]
    cut = 3.0; loud, soft = h[h.rumble > cut], h[h.rumble <= cut]
    return dict(t=[x.strftime('%Y-%m-%d %H:%M') for x in h.index], x=lst(h.hs, 2), y=lst(h.rumble, 3), typ=typ, n=int(len(h)), rho=float(h.corr(method='spearman').iloc[0, 1]), cut=cut,
                loud=float((loud.hs > 1.2192).mean() * 100) if len(loud) else None, soft=float((soft.hs > 1.2192).mean() * 100), nloud=int(len(loud)),
                start=h.index.min().strftime('%b %-d, %Y'))


def a_pairs(C):
    """Two side-by-side questions whose charts live on the station pages: the two wave buoys, and the woods against the island."""
    w = pd.concat([C.H('biddeford-pool').hs.rename('b'), waves_ce(C).hs.rename('c')], axis=1).dropna(); r = w.b / w.c; big = w.c > 1.5
    a = pd.concat([C.H('une-363-woods').air_temp_c.rename('w'), C.H('ram-island').air_temp_c.rename('r')], axis=1).dropna()
    s = a[a.index.month.isin([6, 7, 8])]; d = (s.w - s.r).groupby(s.index.hour).median()
    return dict(ratio=float(r.median()), bigger=float((w.b > w.c).mean() * 100), storm=float(r[big].median()), nstorm=int(big.sum()), day=float(d.max()), night=float(-d.min()))


def a_oxy(C):
    """Low oxygen near the bottom at Camp Ellis over the past year, against the Fathom buoy, the surface buoys, and how layered the water was."""
    ce = C.H('camp-ellis', 'sensors_hourly.csv'); ce = ce[ce.index > ce.index.max() - pd.Timedelta(days=365)]
    pick = lambda w: ce[next(c for c in ce if w in c.lower())]  # noqa: E731
    sat, mg = pick('oxygen saturation').dropna(), pick('dissolved oxygen (mg/l)').dropna(); layer = (ce.iloc[:, 0] - ce.iloc[:, 2]).resample('D').mean()
    fb = C.H('fathom-buoy').do_pct.dropna(); fb = fb[fb.index >= ce.index.min()]
    low = mg[mg < 5]; days = sorted(set(low.index.normalize())); d = sat.resample('D').min(); t = sat.idxmin()
    ss = {n: C.H(s).do_pct.dropna().resample('D').min() for s, n in SONDES.items()}
    season = {12: 'winter', 1: 'winter', 2: 'winter', 3: 'spring', 4: 'spring', 5: 'spring', 6: 'early summer', 7: 'midsummer', 8: 'late summer', 9: 'late summer' if t.day < 23 else 'early fall', 10: 'fall', 11: 'fall'}[t.month]
    out = dict(days5=len(days), season=season, ce_min=float(sat.min()), ce_mgmin=float(mg.min()), ce_min_t=f'{t:%b %-d, %Y}', layer_low=float(layer.reindex(d.nsmallest(5).index).mean()), hours5=int(len(low)))
    if days:
        out['first'], out['last'] = f'{days[0]:%b %-d}', f'{days[-1]:%b %-d, %Y}'
        w = {n: s[days[0]:days[-1]] for n, s in ss.items()}; w = {n: float(s.min()) for n, s in w.items() if len(s) >= 3}
        out['sonde_low'] = min(w.values()) if w else None; out['sonde_ok'] = bool(w) and min(w.values()) > 75
        back = d[days[-1]:][lambda s: s > 80]                      # the first day it stayed over 80% full
        if len(back):
            b = back.index[0]; hs = C.H('camp-ellis').hs
            out.update(back=f'{b:%b %-d}', back_layer=float(layer.get(b, np.nan)), back_wave=float(hs[b - pd.Timedelta(days=1):b + pd.Timedelta('23h')].max()), calm_wave=float(hs[days[0]:days[-1] + pd.Timedelta('23h')].median()))
    else:
        out['sonde_ok'] = False
    if len(fb):
        f = fb.idxmin(); gap = abs((f.normalize() - t.normalize()).days); out.update(fb_min=float(fb.min()), fb_min_t=f'{f:%b %-d}')
        if gap <= 3:
            out['fb_gap'] = 'the same day' if gap == 0 else 'the day before' if gap == 1 and f < t else 'the next day' if gap == 1 else f'within {gap} days of it'
    ix = pd.date_range(d.index.min(), d.index.max()); col = lambda s: lst(s.reindex(ix), 1)  # noqa: E731
    return dict(out, t=[str(x.date()) for x in ix], ce=col(d), fb=col(fb.resample('D').min()), sondes={n: col(s) for n, s in ss.items()}, layer=lst(layer.reindex(ix), 2))


def a_spur(C):
    """Waves on either side of the new jetty spur against the same waves offshore. Every file in the jetty gauges' data folder is one deployment,
    so adding a file made after the spur is finished (and its finish date to events.json) turns this into a before-and-after comparison."""
    sp = json.load(open(os.path.join(HERE, 'events.json'))).get('spur', {}); t0 = pd.Timestamp(sp['started']); t1 = pd.Timestamp(sp['finished']) if sp.get('finished') else None
    off = C.H('camp-ellis').hs; parts = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'buoys', 'camp-ellis-jetty-gauges', 'data', '*.csv'))):
        g_ = pd.read_csv(f); g_.index = pd.to_datetime(g_.time_eastern)
        h = pd.DataFrame({k: g_[g_.gauge == n].significant_wave_height_m.resample('h').mean() for k, n in (('west', 'West gauge'), ('east', 'East gauge'))}).join(off.rename('off')).dropna()
        parts.append(h[h.off > .2])
    h = pd.concat(parts).sort_index(); ph = pd.Series(np.where(h.index < t0, 'before', np.where((h.index > t1) if t1 is not None else False, 'after', 'during')), index=h.index)
    def span(x):
        a, b = x.index.min(), x.index.max(); return f'{a:%B} to {b:%B %Y}' if (a.year, a.month) != (b.year, b.month) else f'{a:%B %Y}'
    st = {k: dict(west=float((x.west / x.off).median()), east=float((x.east / x.off).median()), we=float((x.west / x.east).median()), n=int(len(x)), top=float(x.off.max()), when=span(x)) for k, x in h.groupby(ph) if len(x) >= 48}
    return dict(end=str(h.index.max()), before=st['before'], after=st.get('after'), during=st.get('during'), pts=dict(off=lst(h.off, 2), west=lst(h.west, 2), east=lst(h.east, 2), t=[f'{x:%b %-d, %Y, %-I %p}' for x in h.index], ph=ph.tolist()))


def a_gate(C):
    """Every high tide at the Old Orchard Beach tide gate: the ocean side against the marsh side (written by the marsh's station page)."""
    T = C.H('old-orchard-beach-marsh', 'high_tides.csv').dropna(subset=['wl1_m', 'wl2_m']); gap = T.wl1_m - T.wl2_m
    if len(T) < 5:
        raise ValueError('not enough high tides yet')
    b = T.wl1_m.idxmax()
    small = gap[T.wl1_m < T.wl1_m.quantile(.6)]                  # the same rule as the station page
    return dict(t=[f'{x:%b %-d, %-I:%M %p}' for x in T.index], x=lst(T.wl1_m), y=lst(T.wl2_m), big=float(gap[b]), when=f'{b:%b %-d, %Y}', ordinary=float(small.median()), ocean=float(T.wl1_m[b]), marsh=float(T.wl2_m[b]), up=float(T.wl5_m[b]) if 'wl5_m' in T and np.isfinite(T.wl5_m[b]) else None,
                n=int(len(T)), share=float((gap > .05).mean() * 100), start=f'{T.index.min():%b %-d, %Y}')


def a_coast_marsh(C):
    """Do the Biddeford Pool marsh's daily high and low water follow Portland's? The last 90 days, so a shift in the sensor does not blur it."""
    h = C.ext('portland_hourly.csv'); h.index = utc_to_local(h.time_utc); p, m = h.obs_m.resample('D').agg(['max', 'min', 'count']), C.H('biddeford-pool-marsh').water_level_m.resample('D').agg(['max', 'min', 'count'])
    j = m.join(p, lsuffix='_m', rsuffix='_p').dropna(); j = j[(j.count_m >= 20) & (j.count_p >= 20)]; j = j[j.index > j.index.max() - pd.Timedelta(days=90)]
    if len(j) < 20:
        raise ValueError('not enough days of marsh readings')
    return dict(hi=float(j.max_m.corr(j.max_p)), lo=float(j.min_m.corr(j.min_p)), n=int(len(j)))


def storm_shape(C):
    """Every Camp Ellis storm lined up on its biggest waves: the wind, the waves, and the barometer from two days before to two days after."""
    st, w = storms_ce(C), waves_ce(C).hs; hr = pd.Timedelta(hours=1)
    wind, pres = C.H('ram-island').wind_ms, C.H('biddeford-pool-marsh').pres_kpa * 10
    st = st[st.peak_time.isin(w.index)]
    x = np.arange(-48, 49); out = dict(x=x.tolist())
    for k, s in (('wind', wind), ('hs', w), ('pres', pres)):
        s = s[~s.index.duplicated()]
        M = np.array([s.reindex(pd.date_range(p - 48 * hr, p + 48 * hr, freq='h')).values for p in st.peak_time], dtype=float); M = M[np.isfinite(M).mean(1) > .8]
        if len(M) < 8:
            raise ValueError(f'not enough storms with {k} yet')
        q = np.nanpercentile(M, [25, 50, 75], axis=0); out[k] = [lst(v) for v in q]; out['n_' + k] = int(len(M))
    lag, up, dn = [], [], []
    for p in st.peak_time:
        a = wind[p - 30 * hr:p + 12 * hr].dropna()
        if len(a) > 30: lag.append((p - a.idxmax()) / hr)
        h = w[p] / 2; b, f = w[p - 96 * hr:p][::-1], w[p:p + 96 * hr]
        if (b < h).any() and (f < h).any(): up.append((p - (b < h).idxmax()) / hr); dn.append(((f < h).idxmax() - p) / hr)
    return dict(out, n=int(len(st)), lead=float(np.median(lag)), before=float(np.mean(np.array(lag) > 0) * 100), up=float(np.median(up)), down=float(np.median(dn)), start=f'{st.peak_time.min():%B %Y}')


def a_lag(C):
    """When each part of the coast reaches the top of its yearly cycle (one smooth yearly wave fitted to the daily averages)."""
    ri, wd = C.H('ram-island'), C.H('une-363-woods'); ce = C.H('camp-ellis', 'sensors_hourly.csv'); tc = [c for c in ce if 'Water temperature' in c]
    src = [('Sunlight', 'sun', ri.solar_wm2), ('Air in the 363 Acre Woods', 'air', wd.air_temp_c), ('Air on Ram Island', 'air', ri.air_temp_c), ('Salt marsh water, Biddeford Pool', 'shallow', C.H('biddeford-pool-marsh').water_temp_c), ('Great Pond', 'shallow', C.H('great-pond').water_temp_c),
           ('Forest soil, {depth:4} down', 'soil', wd.soil_t_4), ('Bay surface, Camp Ellis', 'sea', ce[tc[0]]), ('Forest soil, {depth:45} down', 'soil', wd.soil_t_45), ('Sea floor, Camp Ellis', 'sea', ce[tc[-1]])]
    w = 2 * np.pi / 365.25; rows = []; y = pd.Timestamp.now().year - (pd.Timestamp.now().dayofyear < 270)
    for n, k, s in src:
        d = s.dropna().resample('D').mean().dropna()
        if len(d) < 240 or not d.index.month.isin([6, 7, 8]).any():
            continue
        t = (d.index - pd.Timestamp('2026-01-01')).days.values
        b, *_ = np.linalg.lstsq(np.c_[np.ones(len(t)), np.cos(w * t), np.sin(w * t)], d.values, rcond=None)
        pk = (np.arctan2(b[2], b[1]) / w) % 365.25
        rows.append(dict(n=n, k=k, d=int(pk), date=str((pd.Timestamp(y, 1, 1) + pd.Timedelta(days=int(pk))).date()), days=int(len(d))))
    if len(rows) < 6 or not any(r['k'] == 'sun' for r in rows):
        raise ValueError('not enough of a year yet')
    rows.sort(key=lambda r: r['d']); f = {r['n']: r['d'] for r in rows}
    return dict(rows=rows, year=int(y), sun=f['Sunlight'], floor=f.get('Sea floor, Camp Ellis'), surf=f.get('Bay surface, Camp Ellis'), air=f.get('Air on Ram Island'), soil=f.get('Forest soil, {depth:45} down'), last=rows[-1]['n'])


def a_baro(C):
    """Sea level above the predicted tide at Portland against the air pressure at our Biddeford Pool marsh station, hour by hour."""
    h = C.ext('portland_hourly.csv'); h.index = utc_to_local(h.time_utc); s = (h.obs_m - h.pred_m).dropna(); s = s[~s.index.duplicated()] - s.median()
    p = C.H('biddeford-pool-marsh').pres_kpa.dropna() * 10; j = pd.concat([s.rename('s'), p.rename('p')], axis=1).dropna()
    if len(j) < 24 * 90:
        raise ValueError('not enough hours yet')
    b = np.arange(980, 1052, 5); g = j.groupby(pd.cut(j.p, b), observed=True).s; k = g.size() >= 48; q = g.quantile([.25, .5, .75]).unstack()[k]
    sl = np.polyfit(j.p, j.s * 100, 1)[0]                       # cm per hPa; a sea free to adjust would give -1.0
    i = [float(x.mid) for x in q.index]
    return dict(x=i, lo=lst(q[.25]), md=lst(q[.5]), hi=lst(q[.75]), slope=float(-sl), low_p=i[0], low=float(q[.5].iloc[0]), high_p=i[-1], high=float(q[.5].iloc[-1]), n=int(len(j)), r=float(j.corr(method='spearman').iloc[0, 1]), start=f'{j.index.min():%B %Y}')


def a_mud(C):
    """Cloudiness (turbidity) at the four water-quality buoys, hour by hour, by how big the waves are at the Camp Ellis buoy."""
    w = waves_ce(C).hs; e = np.array([0, 1, 2, 3, 5, 99]) / 3.28084; out = {}; n = None; cal = {}
    for k, nm in SONDES.items():
        j = pd.concat([C.H(k).turb_ntu.rename('t'), w.rename('h')], axis=1).dropna(); g = j.groupby(pd.cut(j.h, e, include_lowest=True), observed=False).t
        out[nm] = lst(g.median().where(g.size() >= 24), 2); cal[nm] = float(j.corr(method='spearman').iloc[0, 1]); n = len(j) if n is None else max(n, len(j))
    if sum(v[0] is not None and v[-1] is not None for v in out.values()) < 3:
        raise ValueError('not enough rough hours yet')
    return dict(map=json.load(open(os.path.join(EXT, 'buoy_map.json'))), e=lst(e[:-1]), s=out, rho=cal, n=int(n), start=f'{C.H("old-orchard-beach").index.min():%B %Y}')


def a_pulse(C):
    """The biggest river flood since the water-quality buoys went in, hour by hour at all four."""
    q = C.ext('saco_daily.csv'); q = pd.Series(q.q_cfs.values * 0.0283168, index=pd.to_datetime(q.date)).dropna(); H = {nm: C.H(k).sal_psu for k, nm in SONDES.items()}
    t0 = max(s.dropna().index.min() for s in H.values()).normalize(); v = q[t0 + pd.Timedelta(days=5):]; pk = v.idxmax()
    if v.max() < 2.5 * v.median():
        raise ValueError('no flood since the buoys went in')
    a, b = pk - pd.Timedelta(days=8), min(pk + pd.Timedelta(days=8), max(s.index.max() for s in H.values())); ix = pd.date_range(a, b, freq='h')
    S, B = {}, {}
    for nm, s in H.items():
        s = s[~s.index.duplicated()]; S[nm] = lst(s.reindex(ix).rolling(3, center=True, min_periods=1).median(), 1)
        d = s[a:b].resample('D').median()[lambda x: s[a:b].resample('D').count() >= 10]; B[nm] = [float(s[a - pd.Timedelta(days=7):a + pd.Timedelta(days=2)].median()), float(d.min()), f'{d.idxmin():%b %-d}'] if len(d) else None
    return dict(t=[x.strftime('%Y-%m-%d %H:%M') for x in ix], q=[[str(d.date()), float(x)] for d, x in q[a:b].items()], s=S, b=B, peak=float(v.max()), peak_t=f'{pk:%b %-d, %Y}', month=f'{pk:%B}', name=f'{pk:%B %Y}', usual=float(v.median()), a=f'{a:%b %-d}', z=f'{b:%b %-d}')


def records(C):
    """How long each of our instruments has been recording, when its data end, and whether the water-quality buoys have seen a spring yet."""
    def rd(f):
        try:
            i = f().dropna(how='all').index; return i.min(), i.max()
        except Exception:  # noqa: BLE001
            return None
    def files(pat):
        f = sorted(glob.glob(os.path.join(ROOT, 'buoys', *pat))); x = pd.concat([pd.read_csv(f[0]), pd.read_csv(f[-1])]); return x.set_index(utc_to_local(x['time_utc']))
    src = dict(ce=lambda: C.H('camp-ellis')[['hs']], bp=lambda: C.H('biddeford-pool')[['hs']], wx=lambda: C.H('ram-island')[['air_temp_c']], wq=lambda: C.H('jordan-point')[['sal_psu']], marsh=lambda: C.H('biddeford-pool-marsh')[['water_level_m']],
               gate=lambda: C.H('old-orchard-beach-marsh')[['wl1_m']], radar=lambda: files(('ram-island-radar', 'data', 'collects.csv')), seis=lambda: files(('ram-island-seismometer', 'data', 'shake', 'shake_*.csv')),
               out=lambda: C.ext('saco_daily.csv').assign(d=lambda x: pd.to_datetime(x.date)).set_index('d')[['q_cfs']])
    r = {k: v for k, v in ((k, rd(f)) for k, f in src.items()) if v and pd.notna(v[0])}
    w = r.get('wq'); yrs = range(w[0].year, w[1].year + 1) if w else []
    return dict(age={k: (v[1] - v[0]).days for k, v in r.items()}, thru={dict(ce='wave').get(k, k): v[1] for k, v in r.items()}, start={k: v[0] for k, v in r.items()},
                spring=any(w[0] <= pd.Timestamp(y, 3, 25) and w[1] >= pd.Timestamp(y, 5, 10) for y in yrs))


ANALYSES = [('pairs', a_pairs), ('oxy', a_oxy), ('spur', a_spur), ('gate', a_gate), ('coast_marsh', a_coast_marsh), ('events', a_events), ('msl', a_msl), ('flood', a_flood), ('amax', None), ('surge', a_surge), ('sst', a_sst), ('flow', a_flow), ('air', a_air),
            ('marsh', a_marsh), ('tideclock', a_tideclock), ('strat', a_strat), ('soil', a_soil), ('head', None), ('wrose', a_wrose),
            ('chl', a_chl), ('anova', a_anova), ('coast', a_coast), ('rain', a_rain), ('radar', a_radar),
            ('drift', a_drift), ('shields', a_shields), ('currents', a_currents), ('ode', a_ode), ('seis', a_seis), ('reach', a_reach), ('seisw', a_seisw),
            ('storm', storm_shape), ('lag', a_lag), ('baro', a_baro), ('mud', a_mud), ('pulse', a_pulse)]


def beach_line():
    """The real beach from the north jetty to Ferry Beach (OpenStreetMap coast), as compass bearing and distance from the Camp Ellis buoy, for the compass chart."""
    cfg = json.load(open(os.path.join(ROOT, 'buoys', 'camp-ellis', 'site.json'))); la, lo = cfg['mooring_lat'], cfg['mooring_lon']
    P = max(([p for p in l if 43.4636 < p[1] < 43.4790 and -70.3860 < p[0] < -70.3795] for l in json.load(open(os.path.join(EXT, 'saco_coast.json')))['lines']), key=len)
    x = np.array([(p[0] - lo) * 111320 * np.cos(np.radians(la)) for p in P]); y = np.array([(p[1] - la) * 111132 for p in P])
    return dict(th=lst(np.degrees(np.arctan2(x, y)) % 360, 1), m=lst(np.hypot(x, y), 0))


def run(site):
    C = Ctx(site); R = {}; errors = {}
    for key, fn in ANALYSES:
        try:
            if key == 'amax':
                R[key] = a_amax(C, R['msl'])
            elif key == 'head':
                R[key] = a_headlines(C, R['surge'])
            else:
                R[key] = fn(C)
            print(f'  ✓ {key}')
        except Exception as e:  # noqa: BLE001
            errors[key] = f'{type(e).__name__}: {e}'
            print(f'::warning::analysis "{key}" skipped: {e}')
            traceback.print_exc()
    R['cfg'] = dict(normal=SHORE_NORMAL, beach=beach_line())
    rec = records(C)
    if 'spur' in R: rec['thru']['gauge'] = pd.Timestamp(R['spur'].pop('end'))
    R['_age'], R['_thru'], R['_spring'] = rec['age'], rec['thru'], rec['spring']
    R['_errors'] = errors
    R['_built'] = pd.Timestamp.now(tz=TZ).strftime('%b %d, %Y %I:%M %p')
    return R


if __name__ == '__main__':
    import sys
    R = run(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'site'))
    print(json.dumps({k: (v if k.startswith('_') else '…') for k, v in R.items()}, indent=1, default=str))
