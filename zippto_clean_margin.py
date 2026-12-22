import pandas as pd, numpy as np
o=pd.read_csv('orders.csv'); log=[('raw',len(o))]
o['city']=o.city.str.strip().str.lower().map({'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}); assert o.city.notna().all()
utc=o.created_at.str.endswith('Z')
o['ts']=pd.to_datetime(o.created_at.str.replace('T',' ').str.rstrip('Z'))
o.loc[utc,'ts']+=pd.Timedelta('5h30min')
print('dup ids: distinct ts/gmv/status', o.groupby('order_id')[['ts','gmv','status','discount','delivery_fee']].nunique().max().to_dict())
o=o.sort_values('source_system').drop_duplicates('order_id'); log.append(('drop duplicate ids',len(o)))
o=o[~o.is_test].copy(); log.append(('drop test',len(o)))
print(log, o.ts.min(), o.ts.max(), 'near-dups left', o.duplicated(['customer_id','store_id','ts','gmv']).sum())
r=o[o.order_id.str.endswith('-R')].copy(); b=o[~o.order_id.str.endswith('-R')].copy()
r['base']=r.order_id.str[:-2]
m=r.merge(b,left_on='base',right_on='order_id',suffixes=('_r',''))
print('refunds',len(r),'matched',len(m),m.status.value_counts().to_dict(),(-m.gmv_r/m.gmv).describe().round(2).to_dict())
b['refund']=b.order_id.map(-r.groupby('base').gmv.sum()).fillna(0)
c=pd.read_csv('customers.csv')
print('city mismatch vs store', (b.city!=b.store_id.str[1:4].map({'BEN':'Bengaluru','MUM':'Mumbai','GUR':'Gurugram','HYD':'Hyderabad'})).sum())
b['hour']=b.ts.dt.hour; L=pd.Timestamp('2026-09-28')
b['post']=b.ts>=L
b['night']=b.hour<4
print(b.groupby(['post','night']).size()); print(b.groupby(['post','hour']).size().unstack(0).head(8))
print(b.status.value_counts(), b.groupby('status').delivered_minutes.count())
e=pd.read_csv('experiment_assignment.csv'); b=b.merge(e[['customer_id','experiment_group']],how='left')
print(b.groupby(['post','night','experiment_group']).delivery_fee.value_counts().unstack().fillna(0))
print(pd.crosstab(b.promo_code.fillna('none'),[b.post,b.night]))
d=b[b.status!='CANCELLED'].copy()
s=pd.read_csv('stores.csv'); print(s.night_enabled.value_counts())
rc=pd.read_csv('cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
d['net_rev']=0.22*(d.gmv-d.discount)+d.delivery_fee   # cost-sheet definition (headline)
d['net_rev_ref']=0.22*(d.gmv-d.discount-d.refund).clip(lower=0)+d.delivery_fee   # sensitivity: refunds reverse GMV
d['rider']=d.hour.map(rc); d['pack']=7
n=d.post&d.night&d.store_id.isin(s[s.night_enabled].store_id)
total=2300*s.night_enabled.sum()*len(pd.date_range(L,d.ts.max().normalize()))
k=d[n].groupby([d.store_id,d.ts.dt.date]).size()
d['store_cost']=0.0; d.loc[n,'store_cost']=2300/d[n].groupby([d.store_id,d.ts.dt.date]).order_id.transform('size')
assert len(k)==s.night_enabled.sum()*len(pd.date_range(L,d.ts.max().normalize()))
print('store-nights',s.night_enabled.sum()*len(pd.date_range(L,d.ts.max().normalize())),'with orders',len(k),'night orders',n.sum(),'per order',total/n.sum())
d['cm']=d.net_rev-d.rider-d['pack']-d.store_cost
d['cm_ref']=d.net_rev_ref-d.rider-d['pack']-d.store_cost
d['band']=pd.cut(d.hour,[-1,3,5,11,17,21,23],labels=['00-04','04-06','06-12','12-18','18-22','22-24'])
P=d[d.post]
for g in ['band','city','night']:
    print(P.groupby([g],observed=True)[['net_rev','rider','pack','store_cost','cm']].mean().round(2))
print(P[P.night].groupby('city')[['net_rev','rider','store_cost','cm']].mean().round(2))
print(P[P.night].groupby('experiment_group').cm.mean(), 'night total cm',P[P.night].cm.sum())
