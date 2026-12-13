import json
from copy import deepcopy
from pathlib import Path
import unittest
from engine import schedule,risk,validate
from app import calculate
from test_engine import task,model
ROOT=Path(__file__).resolve().parents[1]
class ReviewTests(unittest.TestCase):
 def test_no_future_duration_in_priority(self):
  base=model([task('A',1,r='x'),task('B',2,r='x')],{'x':dict(name='x',capacity=1,rate=1)})
  drawn=deepcopy(base);drawn['tasks'][0].update(duration=10,pessimistic=10)
  s=schedule(drawn,'shortest',priority_model=base)
  self.assertEqual(s['tasks']['A']['start'],0)
  self.assertEqual(s['tasks']['B']['start'],10)
 def test_original_baseline_after_edit(self):
  base=json.loads((ROOT/'data/project.json').read_text(encoding='utf-8'));edit=deepcopy(base)
  edit['tasks'][0].update(duration=5,optimistic=3.75,pessimistic=7.5)
  r=calculate({'model':edit,'baseline_model':base,'runs':2})
  self.assertEqual(r['plan']['duration'],24);self.assertEqual(r['baseline']['duration'],20)
 def test_exact_predecessor_completion(self):
  x=model([task('A',1),task('B',1.000000005),task('C',1,['B'])]);s=schedule(x)
  self.assertGreaterEqual(s['tasks']['C']['start'],s['tasks']['B']['finish'])
 def test_risk_bound_limit_validated_upfront(self):
  x=model([task('A',9999)]);x['tasks'][0].update(optimistic=9998,pessimistic=15000)
  with self.assertRaises(ValueError):validate(x)
 def test_risk_uses_nominal_priority(self):
  x=json.loads((ROOT/'data/project.json').read_text(encoding='utf-8'))
  self.assertEqual(risk(x,500,430912)['on_time'],.742)
if __name__=='__main__':unittest.main()

class IndependentEnumerationTests(unittest.TestCase):
 def test_exact_enumerator_hand_cases(self):
  from research_check import exact
  for capacity,end in [(1,5),(2,3)]:
   x=model([task('A',2,r='x'),task('B',3,r='x')],{'x':dict(name='x',capacity=capacity,rate=1)})
   self.assertEqual(exact(x)['optimum'],end)
  self.assertEqual(exact(model([task('A',2),task('B',3,['A'])]))['optimum'],5)
