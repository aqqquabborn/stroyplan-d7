import unittest
from engine import cpm, schedule, risk, validate

def task(i,d,p=(),r=None,units=1,release=0):
 return dict(id=i,name=i,duration=d,optimistic=d,pessimistic=d,predecessors=list(p),resource=r,units=units,release=release)
def model(tasks,resources=None):return dict(tasks=tasks,resources=resources or {},deadline=20)
class EngineTests(unittest.TestCase):
 def test_chain(self):
  x=model([task('A',2),task('B',3,['A'])]);c=cpm(x)
  self.assertEqual(c['duration'],5);self.assertEqual(c['critical'],['A','B'])
  self.assertEqual(schedule(x)['duration'],5)
 def test_parallel_join(self):
  x=model([task('A',1),task('B',2,['A']),task('C',4,['A']),task('D',1,['B','C'])]);c=cpm(x)
  self.assertEqual(c['duration'],6);self.assertEqual(c['tasks']['B']['slack'],2)
  self.assertEqual(schedule(x)['tasks']['D']['start'],5)
 def test_resource_contention(self):
  x=model([task('A',2,r='crew'),task('B',3,r='crew')],{'crew':dict(name='Бригада',capacity=1,rate=10)})
  s=schedule(x);self.assertEqual(s['duration'],5);self.assertEqual(s['cost'],50)
  x['resources']['crew']['capacity']=2;self.assertEqual(schedule(x)['duration'],3)
 def test_release(self):
  x=model([task('A',2,release=3),task('B',1,['A'])]);self.assertEqual(schedule(x)['duration'],6)
  self.assertEqual(cpm(x)['duration'],6)
 def test_reject_bad_inputs(self):
  cases=[model([task('A',0)]),model([task('A',float('nan'))]),model([task('A',-1)]),model([task('A',1,['B'])]),model([task('A',1,['B']),task('B',1,['A'])]),model([task('A',1,r='x')]),model([task('A',1,r='x',units=2)],{'x':dict(name='x',capacity=1,rate=1)}),model([task('A',1),task('A',2)])]
  for x in cases:
   with self.subTest(x=x),self.assertRaises(ValueError):validate(x)
 def test_risk_reproducibility(self):
  x=model([task('A',2)]);x['tasks'][0].update(optimistic=1,pessimistic=4)
  a=risk(x,30,123);self.assertEqual(a,risk(x,30,123));self.assertEqual(len(a['durations']),30)
  self.assertTrue(1<=a['p50']<=a['p90']<=4)
 def test_capacity_two_units(self):
  x=model([task('A',2,r='x',units=2),task('B',1,r='x')],{'x':dict(name='x',capacity=2,rate=1)})
  self.assertEqual(schedule(x)['duration'],3)
 def test_freed_resource_same_instant(self):
  x=model([task('A',2,r='x'),task('B',3,['A'],r='x')],{'x':dict(name='x',capacity=1,rate=1)})
  self.assertEqual(schedule(x)['tasks']['B']['start'],2)
if __name__=='__main__':unittest.main()
