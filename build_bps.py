"""Export the same deterministic task graph to native BPsimulator JSON.
Scale: 1 working day = 1 simulation minute. AND split/join enum = 0.
"""
import json
from pathlib import Path
from uuid import uuid5,NAMESPACE_URL
ROOT=Path(__file__).resolve().parent

def build(finisher_capacity=1,delivery_delay=0):
 m=json.loads((ROOT/'data/project.json').read_text(encoding='utf-8'))
 objs={}
 def uid(key):return str(uuid5(NAMESPACE_URL,'stroyplan-d7/'+key))
 def add(key,cls,name,x,y,process=True,**kw):
  o=dict(id=uid(key),name=name,position=dict(top=y,left=x),objType='bpObject' if process else 'bpSubject',objClass=cls)
  if process:o.update(prior=dict(objects=[],execLogic=0),next=dict(objects=[],allocLogic=0))
  o.update(kw);objs[o['id']]=o;return o
 pos={'A':(320,130),'B':(80,305),'C':(320,215),'D':(320,305),'E':(105,400),'F':(320,400),'G':(535,400),'H':(215,500),'I':(535,500),'J':(215,600),'K':(535,600),'L':(70,700),'M':(320,700),'N':(535,700),'O':(320,810),'P':(320,910)}
 gen=add('start','bpGenerator','Начало ремонта',320,40,timeRanges=[dict(fromSec=32400,toSec=32401,count=1,distrType=0)],allocation=0,globalPriority=0,batchSize=1)
 fun={}
 for t in m['tasks']:
  d=t['duration']+(delivery_delay if t['id']=='B' else 0)
  fun[t['id']]=add(t['id'],'bpFunction',t['id']+' '+t['name'],*pos[t['id']],input=dict(objects=[]),output=dict(objects=[]),regulate=dict(objects=[]),execute=dict(objects=[],execResource=0),support=dict(objects=[]),runTimeMin=d,runTimeMax=d,runTimeMult=60,batchSize=1,batchFill=False)
 checkpoint=add('done','bpCheckPoint','Ремонт завершён',320,1000,allowFilter=[])
 resources={}
 for i,(r,v) in enumerate(m['resources'].items()):
  capacity=finisher_capacity if r=='finish' else v['capacity']
  resources[r]=add(r,'bpExecute',v['name'],820,130+i*145,False,count=capacity,costValue=v['rate'],costPeriod=60,timeRanges=[dict(fromSec=0,toSec=86400)])
 def flow(a,b):
  a['next']['objects'].append(dict(obj=b['id'],transferTimeMin=0,transferTimeMax=0,transferMult=60,allocationPercent=100))
  b['prior']['objects'].append(dict(obj=a['id'],localPriority=0))
 flow(gen,fun['A'])
 for t in m['tasks']:
  for p in t['predecessors']:flow(fun[p],fun[t['id']])
  if t['resource']:
   fun[t['id']]['execute']['objects'].append(dict(obj=resources[t['resource']]['id'],costPerTask=False,costValue=0,priority=0))
 flow(fun['P'],checkpoint)
 return dict(info=dict(id=uid('model'),name=f'СтройПлан D7 — {finisher_capacity} отделочная бригада',description='Учебный объект. 1 рабочий день = 1 минута. AND-синхронизация. Время проверяется в BPsimulator. Полные затраты параллельного проекта рассчитываются только в Python.',created='Fri, 11 Dec 2026 00:00:00 GMT',lastSaved=None,revision=0,coreVersion='2.0.1',filename=None),objects=objs)
if __name__=='__main__':
 out=ROOT/'bpsimulator';out.mkdir(exist_ok=True)
 for file,cap,delay in [('01_base.json',1,0),('02_finish2.json',2,0),('03_delay8.json',1,8)]:
  (out/file).write_text(json.dumps(build(cap,delay),ensure_ascii=False,separators=(',',':')),encoding='utf-8')
 print('Exported 3 native BPsimulator models; 16 tasks; AND joins/splits.')
