import pandas as pd, numpy as np, io, contextlib
from scipy import stats
with contextlib.redirect_stdout(io.StringIO()): exec(open('zippto_clean_margin.py').read())
e=pd.read_csv('experiment_assignment.csv').merge(pd.read_csv('customers.csv'),on='customer_id')
L=pd.Timestamp('2026-09-28'); e['signup_date']=pd.to_datetime(e.signup_date)
e['var_cm']=0
d['vcm']=d.cm+d.store_cost
def agg(x,p):
    g=x.groupby('customer_id')
    return pd.DataFrame({p+'n':g.size(),p+'cm':g.cm.sum(),p+'vcm':g.vcm.sum(),p+'gmv':g.gmv.sum()})
for p,x in [('pre_',d[~d.post]),('all_',d[d.post]),('night_',d[d.post&d.night]),('day_',d[d.post&~d.night])]:
    e=e.join(agg(x,p),on='customer_id')
e=e.fillna({c:0 for c in e.columns if c[:3] in('pre','all','nig','day')})
for p in ['pre_','all_','night_','day_']: e[p+'conv']=(e[p+'n']>0).astype(int)
t=e.experiment_group=='free_delivery'
print('SRM p',stats.chisquare(e.experiment_group.value_counts()).pvalue)
print('city p',stats.chi2_contingency(pd.crosstab(e.city,e.experiment_group))[1],'signup p',stats.mannwhitneyu(e.signup_date[t].astype('int64'),e.signup_date[~t].astype('int64')).pvalue,'signed after launch',(e.signup_date>=L).sum())
def row(name,a,b):
    diff=a.mean()-b.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b))
    print(f'{name:28s} C={b.mean():9.3f} T={a.mean():9.3f} diff={diff:8.3f} CI=({diff-1.96*se:.3f},{diff+1.96*se:.3f}) p={2*stats.norm.sf(abs(diff/se)):.4g}')
for c in ['pre_conv','pre_n','pre_gmv','pre_cm','night_conv','night_n','day_conv','day_n','all_conv','all_n','night_cm','night_vcm','day_cm','all_cm','all_vcm']:
    row(c,e[t][c],e[~t][c])
def ratio(name,num,den):
    out=[]
    for m in (t,~t):
        y,x=e[m][num],e[m][den]; R=y.sum()/x.sum(); out.append((R,((y-R*x).var())/len(y)/x.mean()**2))
    (a,va),(b,vb)=out; diff=a-b; se=np.sqrt(va+vb)
    print(f'{name:28s} C={b:9.3f} T={a:9.3f} diff={diff:8.3f} CI=({diff-1.96*se:.3f},{diff+1.96*se:.3f}) p={2*stats.norm.sf(abs(diff/se)):.4g}')
for p in ['pre_','night_','day_','all_']:
    ratio(p+'AOV',p+'gmv',p+'n'); ratio(p+'cm/order',p+'cm',p+'n')
n=e.groupby('experiment_group').size()
w=d[d.post].copy(); w['week']=(w.ts-L).dt.days//7+1
w=w.merge(e[['customer_id','experiment_group']].drop(columns=[]),on='customer_id',suffixes=('_x',''))
for lab,x in [('night',w[w.night]),('all',w)]:
    k=x.groupby(['week','experiment_group']).size().unstack()/n
    k['lift%']=(k.free_delivery/k.control-1)*100
    print(lab,'orders per assigned customer\n',k.round(4))
print('ADJUSTED')
X=np.column_stack([np.ones(len(e)),t.astype(float)]+[v-v.mean() for v in [e.pre_n,e.pre_conv,e.pre_cm,e.signup_date.astype('int64')/8.64e13,(e.city=='Mumbai')*1.0,(e.city=='Gurugram')*1.0,(e.city=='Hyderabad')*1.0]])
for c in ['night_conv','night_n','all_n','night_cm','all_cm','all_vcm']:
    y=e[c].values.astype(float); b=np.linalg.lstsq(X,y,rcond=None)[0]; r=y-X@b
    inv=np.linalg.inv(X.T@X); V=inv@(X.T*r**2)@X@inv; se=np.sqrt(V[1,1])
    print(c,round(b[1],4),(round(b[1]-1.96*se,4),round(b[1]+1.96*se,4)))
