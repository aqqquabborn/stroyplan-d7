"""Reproduce all report numbers: python3 experiments.py."""
import argparse
import csv
import json
from pathlib import Path
from engine import schedule, risk, scenario
ROOT=Path(__file__).resolve().parent
SCENARIOS=[
 ('base','Исходный план',{},'slack'),
 ('delay3','Поставка +3 дня',dict(delivery_delay=3),'slack'),
 ('delay8','Поставка +8 дней',dict(delivery_delay=8),'slack'),
 ('finish2','Две отделочные бригады',dict(finisher_capacity=2),'slack'),
 ('electric2','Две бригады электриков',dict(electrician_capacity=2),'slack'),
 ('shortest','Сначала короткие работы',{},'shortest'),
 ('delay8_finish2','Поставка +8 дней, отделочников 2',dict(delivery_delay=8,finisher_capacity=2),'slack'),
]
def run(runs=5000, seed=430912):
 model=json.loads((ROOT/'data/project.json').read_text(encoding='utf-8'))
 out=ROOT/'results';out.mkdir(exist_ok=True)
 results=[]
 for key,name,opts,policy in SCENARIOS:
  m=scenario(model,**opts);s=schedule(m,policy);r=risk(m,runs,seed,policy)
  results.append(dict(id=key,name=name,parameters=opts,policy=policy,schedule=s,risk=r))
 (out/'experiments.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
 with (out/'comparison.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.writer(f);writer.writerow(['Сценарий','CPM, дни','Расписание, дни','Затраты, руб.','P50, дни','P90, дни','Вероятность срока','Нижняя 95%','Верхняя 95%'])
  for x in results:
   s,r=x['schedule'],x['risk'];writer.writerow([x['name'],s['cpm']['duration'],s['duration'],s['cost'],r['p50'],r['p90'],r['on_time'],*r['on_time_ci95']])
 with (out/'risk_runs.csv').open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(['Прогон']+[x['id'] for x in results])
  for i in range(runs):w.writerow([i+1]+[x['risk']['durations'][i] for x in results])
 with (out/'base_schedule.csv').open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(['Код','Работа','Старт','Финиш','Резерв CPM','Ожидание ресурса','Причина'])
  for t in model['tasks']:
   v=results[0]['schedule']['tasks'][t['id']];c=results[0]['schedule']['cpm']['tasks'][t['id']]
   w.writerow([t['id'],t['name'],v['start'],v['finish'],c['slack'],v['resource_wait'],v['reason']])
 return results
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--runs',type=int,default=5000);p.add_argument('--seed',type=int,default=430912);a=p.parse_args()
 for x in run(a.runs,a.seed):
  s,r=x['schedule'],x['risk'];print(f'{x["id"]:17s} CPM={s["cpm"]["duration"]:.1f} schedule={s["duration"]:.1f} cost={s["cost"]:.0f} P90={r["p90"]:.2f} on_time={r["on_time"]:.1%}')
