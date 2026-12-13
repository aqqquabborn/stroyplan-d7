"""Independent exact enumeration for the small integer benchmark.
Enumerates simultaneous starts, including deliberate idle while another task runs.
Not used by the interactive heuristic. No releases/calendars in this benchmark.
"""
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import json
from engine import scenario, schedule, risk
ROOT=Path(__file__).resolve().parent

def exact(model):
 tasks=model['tasks'];n=len(tasks);idx={t['id']:i for i,t in enumerate(tasks)}
 assert all(t['duration']==int(t['duration']) and not t.get('release',0) for t in tasks)
 pred=[sum(1<<idx[p] for p in t['predecessors']) for t in tasks]
 resource=list(model['resources']);caps=[model['resources'][r]['capacity'] for r in resource]
 ri=[resource.index(t['resource']) if t['resource'] else -1 for t in tasks]
 @lru_cache(None)
 def solve(now,done,running):
  if done==(1<<n)-1:return now,()
  occupied={i for i,e in running};used=[0]*len(resource)
  for i,e in running:
   if ri[i]>=0:used[ri[i]]+=tasks[i].get('units',1)
  ready=[i for i in range(n) if not done>>i&1 and i not in occupied and done&pred[i]==pred[i]]
  best=(float('inf'),())
  for k in range(len(ready)+1):
   for subset in combinations(ready,k):
    if not subset and not running:continue
    demand=used[:]
    for i in subset:
     if ri[i]>=0:demand[ri[i]]+=tasks[i].get('units',1)
    if any(v>cap for v,cap in zip(demand,caps)):continue
    active=tuple(sorted(running+tuple((i,now+int(tasks[i]['duration'])) for i in subset)))
    nxt=min(e for i,e in active);completed=done
    for i,e in active:
     if e==nxt:completed|=1<<i
    tail=tuple((i,e) for i,e in active if e>nxt)
    end,path=solve(nxt,completed,tail)
    if end<best[0]:best=(end,tuple((tasks[i]['id'],now,now+tasks[i]['duration']) for i in subset)+path)
  return best
 end,path=solve(0,0,())
 return dict(optimum=end,schedule={i:dict(start=a,finish=b) for i,a,b in path},states=solve.cache_info().currsize)

if __name__=='__main__':
 m=json.loads((ROOT/'data/project.json').read_text(encoding='utf-8'));checks=[]
 for name,opts in [('base',{}),('finish2',{'finisher_capacity':2}),('electric2',{'electrician_capacity':2}),('delay8',{'delivery_delay':8})]:
  x=scenario(m,**opts);e=exact(x);checks.append(dict(id=name,heuristic=schedule(x)['duration'],exact=e))
  print(name,checks[-1]['heuristic'],e['optimum'],e['states'],flush=True)
 (ROOT/'results/exact_check.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
 # Independent random seeds: robustness check, not additional fitted data.
 seed_results=[]
 for seed in [17463,912430]:
  for name,opts in [('base',{}),('finish2',{'finisher_capacity':2}),('electric2',{'electrician_capacity':2}),('delay8',{'delivery_delay':8})]:
   r=risk(scenario(m,**opts),2000,seed)
   seed_results.append(dict(id=name,seed=seed,runs=2000,p90=r['p90'],on_time=r['on_time'],ci=r['on_time_ci95']))
 (ROOT/'results/seed_check.json').write_text(json.dumps(seed_results,ensure_ascii=False,indent=2),encoding='utf-8')
 # Paired indicators use the same task draws; CI is a normal approximation.
 import statistics,math
 results=json.loads((ROOT/'results/experiments.json').read_text(encoding='utf-8'))
 base=results[0]['risk']['durations'];paired=[]
 for x in results[1:]:
  diffs=[int(a<=22)-int(b<=22) for a,b in zip(x['risk']['durations'],base)]
  delta=statistics.mean(diffs);se=statistics.stdev(diffs)/math.sqrt(len(diffs))
  paired.append(dict(id=x['id'],delta_probability=delta,ci95=[delta-1.96*se,delta+1.96*se],runs=len(diffs)))
 (ROOT/'results/paired_comparison.json').write_text(json.dumps(paired,ensure_ascii=False,indent=2),encoding='utf-8')
 print('Seed and paired comparisons saved.')
