import csv,math,json,collections
# Percentages leave out 'na' and 'unclear' codes, as the protocol requires.
R=list(csv.DictReader(open('coding_results.csv')))
def wil(k,n,z=1.96):
    if n==0:return(0,0)
    p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return(round(100*(c-h),1),round(100*(c+h),1))
out={}
for P in ['P1','P2','P3','P4','P5']:
    cnt=collections.Counter(r[P] for r in R); app=[r for r in R if r[P] not in ('na','unclear')]; n=len(app); k=sum(r[P]=='present' for r in app)
    out[P]=dict(counts=dict(cnt),n=n,present=k,pct=round(100*k/n,1),ci=wil(k,n))
mr=sum(r['main_risk']=='True' for r in R)
out['main_risk']=dict(k=mr,n=len(R),pct=round(100*mr/len(R),1),ci=wil(mr,len(R)))
out['gateway']=dict(collections.Counter(r['gateway'] for r in R))
out['language']=dict(collections.Counter(r['language'] for r in R))
out['year']=dict(sorted(collections.Counter(r['created'] for r in R).items()))
out['allfive']=sum(all(r[P]=='present' for P in ['P2','P3','P4','P5']) and r['P1'] in('present','na') for r in R)
print(json.dumps(out,indent=1));json.dump(out,open('results_summary.json','w'),indent=1)
