import pandas as pd, io, contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('zippto_clean_margin.py').read())
e=pd.read_csv('experiment_assignment.csv')
x=d.drop(columns=['experiment_group'],errors='ignore').merge(e[['customer_id','experiment_group']],how='left')
x['week']=((x.ts-pd.Timestamp('2026-08-03')).dt.days//7+1)
x['launch_week']=((x.ts-L).dt.days//7+1).where(x.post)
x['on_time']=(x.delivered_minutes<=x.promised_minutes).where(x.delivered_minutes.notna())
x['date']=x.ts.dt.date
keep=['order_id','customer_id','store_id','city','ts','date','week','launch_week','hour','band','night','post','experiment_group','status','gmv','discount','delivery_fee','refund','net_rev','net_rev_ref','rider','pack','store_cost','cm','cm_ref','on_time']
x[keep].to_parquet('orders_clean.parquet',index=False); print(x[keep].shape, x.week.min(), x.week.max(), x.on_time.mean(), x.groupby('night').on_time.mean())
