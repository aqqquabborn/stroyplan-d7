import json
from pathlib import Path
import unittest
from engine import schedule, scenario, risk
from app import calculate, to_csv
ROOT=Path(__file__).resolve().parents[1]
class ProjectTests(unittest.TestCase):
 def setUp(self):self.m=json.loads((ROOT/'data/project.json').read_text(encoding='utf-8'))
 def test_known_dataset_and_capacity_invariants(self):
  for options in ({},{'finisher_capacity':2},{'electrician_capacity':2},{'delivery_delay':8}):
   m=scenario(self.m,**options);s=schedule(m)
   for t in m['tasks']:
    v=s['tasks'][t['id']]
    for p in t['predecessors']:self.assertGreaterEqual(v['start'],s['tasks'][p]['finish'])
   for r,resource in m['resources'].items():
    times=sorted({v[k] for v in s['tasks'].values() for k in ('start','finish')})
    for a,b in zip(times,times[1:]):
     mid=(a+b)/2
     used=sum(v['units'] for v in s['tasks'].values() if v['resource']==r and v['start']<=mid<v['finish'])
     self.assertLessEqual(used,resource['capacity'])
  self.assertEqual(schedule(self.m)['cpm']['duration'],17)
  self.assertEqual(schedule(self.m)['duration'],20)
 def test_interventions(self):
  self.assertEqual(schedule(scenario(self.m,delivery_delay=3))['duration'],20)
  self.assertEqual(schedule(scenario(self.m,delivery_delay=8))['duration'],21)
  self.assertEqual(schedule(scenario(self.m,finisher_capacity=2))['duration'],19)
 def test_calculation_export(self):
  x=calculate({'model':self.m,'options':{'finisher_capacity':2},'runs':10,'seed':7})
  self.assertEqual(x['plan']['duration'],19);self.assertEqual(x['baseline']['duration'],20)
  self.assertIn('Проверка и приёмка',to_csv(x));self.assertEqual(len(x['risk']['durations']),10)
 def test_bad_requests(self):
  for payload in ({'model':self.m,'runs':True},{'model':self.m,'options':{'delivery_delay':-1}},{'model':self.m,'policy':'nope'},{'model':self.m,'options':{'finisher_capacity':0}}):
   with self.subTest(payload=payload),self.assertRaises(ValueError):calculate(payload)
if __name__=='__main__':unittest.main()
