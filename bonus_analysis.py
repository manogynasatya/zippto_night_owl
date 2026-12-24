import pandas as pd, numpy as np, duckdb
from scipy import stats
d = pd.read_parquet('orders_clean.parquet')
a = pd.read_csv('experiment_assignment.csv')
L = pd.Timestamp('2026-09-28')

# ---------- Bonus 1: do night users also order more during the day? ----------
day = d[~d.night]
pre = day[~day.post].groupby('customer_id').size().rename('pre_day')
post = day[day.post].groupby('customer_id').size().rename('post_day')
nu = d[d.night & d.post].groupby('customer_id').size().rename('night_n')
c = a.set_index('customer_id')[['experiment_group']].join([pre, post, nu]).fillna(0)
c['night_user'] = c.night_n > 0
c['pre_wk'] = c.pre_day / 8; c['post_wk'] = c.post_day / 8; c['chg'] = c.post_wk - c.pre_wk
def ci(x, y):
    dif = x.mean() - y.mean(); se = np.sqrt(x.var()/len(x) + y.var()/len(y)); return dif, dif-1.96*se, dif+1.96*se
print('night users', c.night_user.sum(), 'others', (~c.night_user).sum())
print(c.groupby('night_user')[['pre_wk', 'post_wk', 'chg']].mean().round(3))
print('naive post-launch day orders/wk gap (night - other): %.3f (%.3f, %.3f)' % ci(c[c.night_user].post_wk, c[~c.night_user].post_wk))
print('pre-launch gap (selection): %.3f (%.3f, %.3f)' % ci(c[c.night_user].pre_wk, c[~c.night_user].pre_wk))
print('difference-in-differences (change in day orders/wk): %.3f (%.3f, %.3f)' % ci(c[c.night_user].chg, c[~c.night_user].chg))
# matched on pre-launch day frequency (bins), to compare like with like
c['bin'] = pd.qcut(c.pre_day, 6, duplicates='drop')
m = c.groupby(['bin', 'night_user'], observed=True)[['pre_wk', 'post_wk']].mean().unstack().round(3); print(m)
w = c.groupby('bin', observed=True).apply(lambda g: (g[g.night_user].chg.mean() - g[~g.night_user].chg.mean(), len(g[g.night_user])))
print('within-bin DiD weighted by night users: %.3f' % (sum(x*n for x, n in w) / sum(n for _, n in w)))
for g, x in c.groupby('experiment_group'):
    print(g, 'night users DiD', '%.3f (%.3f, %.3f)' % ci(x[x.night_user].chg, x[~x.night_user].chg))

# ---------- Bonus 2: 4-week night demand forecast ----------
n = d[d.night & d.post].groupby(['date', 'city']).size().unstack().fillna(0)
n.index = pd.to_datetime(n.index); n['Total'] = n.sum(axis=1)
print(n.tail(3)); print('days', len(n), n.index.min().date(), n.index.max().date())
print((n.Total.groupby(n.index.dayofweek).mean() / n.Total.mean()).round(3).to_dict())
n.to_csv('night_daily_orders.csv')
