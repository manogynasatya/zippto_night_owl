"""4-week night demand forecast. Back-test on the last 2 weeks, then forecast 28 days after the data ends."""
import pandas as pd, numpy as np
d = pd.read_parquet('orders_clean.parquet'); a = pd.read_csv('experiment_assignment.csv')
n = d[d.night & d.post].merge(a[['customer_id']].assign(), on='customer_id')
day = pd.to_datetime(n.date)
daily = n.groupby([day, 'city', 'experiment_group']).size().rename('orders').reset_index().rename(columns={'date': 'ds'})
cities = sorted(d.city.unique()); idx = pd.date_range('2026-09-28', '2026-11-22')
tot = daily.groupby('ds').orders.sum().reindex(idx)
wk = ((tot.index - tot.index[0]).days // 7)
print('night orders per week:', tot.groupby(wk).sum().to_dict())
bycity = daily.groupby(['ds', 'city']).orders.sum().unstack().reindex(idx).fillna(0)
grp = daily.groupby(['ds', 'experiment_group']).orders.sum().unstack().reindex(idx)
print('weekly orders by group:\n', grp.groupby(wk).sum())

def dow_factors(s):  # day-of-week index relative to the mean (weak effect: +-3%)
    f = s.groupby(s.index.dayofweek).mean() / s.mean(); return f
def fc_level(train, h, win):
    base = train.iloc[-win:].mean(); f = dow_factors(train)
    fut = pd.date_range(train.index[-1] + pd.Timedelta(days=1), periods=h)
    return pd.Series([base * f[x.dayofweek] for x in fut], index=fut)
def fc_trend(train, h):
    x = np.arange(len(train)); b = np.polyfit(x, train.values, 1)
    fut = pd.date_range(train.index[-1] + pd.Timedelta(days=1), periods=h)
    return pd.Series(np.polyval(b, np.arange(len(train), len(train) + h)), index=fut)
# ---- back-test: train on first 42 days, predict the last 14 (weeks 7-8)
tr, te = tot.iloc[:42], tot.iloc[42:]
res = {}
for name, f in [('mean last 7d', fc_level(tr, 14, 7)), ('mean last 14d', fc_level(tr, 14, 14)), ('mean last 28d', fc_level(tr, 14, 28)),
                ('linear trend', fc_trend(tr, 14)), ('mean all 42d', fc_level(tr, 14, 42))]:
    res[name] = (np.mean(np.abs(f - te) / te) * 100, abs(f.sum() - te.sum()) / te.sum() * 100)
print(pd.DataFrame(res, index=['daily MAPE %', 'abs error on 2-wk total %']).T.round(2))
# ---- final: mean of last 14 days x day-of-week factors; interval from back-test daily residuals scaled to 28-day total
H = 28
fut = pd.date_range(idx[-1] + pd.Timedelta(days=1), periods=H)
rows = []
for c in cities + ['Total']:
    s = tot if c == 'Total' else bycity[c]
    f = fc_level(s, H, 14); r = f.copy()
    # day-level 80% band from the series' own residual spread over the last 28 days (level-model residuals)
    resid = (s.iloc[-28:] - s.iloc[-28:].mean()); sd = resid.std()
    for dt, v in f.items(): rows.append((dt, c, v, max(v - 1.28 * sd, 0), v + 1.28 * sd))
out = pd.DataFrame(rows, columns=['date', 'city', 'forecast', 'low80', 'high80'])
out['week'] = ((out.date - fut[0]).dt.days // 7) + 1
sd_day = {c: ((tot if c == 'Total' else bycity[c]).iloc[-28:]).std() for c in cities + ['Total']}
W = out.groupby(['city', 'week']).forecast.sum().rename('forecast').reset_index()
W['low80'] = [max(r.forecast - 1.28 * sd_day[r.city] * np.sqrt(7 + 49 / 14), 0) for r in W.itertuples()]
W['high80'] = [r.forecast + 1.28 * sd_day[r.city] * np.sqrt(7 + 49 / 14) for r in W.itertuples()]
# band = day-to-day noise over 7 days plus the error of estimating the level from 14 days; it does not cover a structural change
W = W.round(0); W.to_csv('night_forecast_weekly.csv', index=False); print(W.to_string(index=False))
tt = out[out.city == 'Total']; print('28-day total', round(tt.forecast.sum()), 'avg/day', round(tt.forecast.mean(), 1))
# ---- scenario: fee restored for all users => per-user night rate of the control group, applied to all 42,000 users
ctrl_rate = grp.control.iloc[-14:].sum() / 14 / (a.experiment_group == 'control').sum()
scen = ctrl_rate * len(a)
print('status quo avg/day %.0f; fee restored for everyone avg/day %.0f (%.1f%% lower)' % (tt.forecast.mean(), scen, 100 * (1 - scen / tt.forecast.mean())))
out.to_csv('night_forecast_28d.csv', index=False)
