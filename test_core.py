import unittest,tempfile
from pathlib import Path
from agency_core import *
from exporters import html_export
class Tests(unittest.TestCase):
 def setUp(self):
  self.s=new_state('音樂節'); self.s['brief']={'project_name':'測試','project_types':['activity','brand'],'budget_twd':100};commit(self.s,'brief',self.s['brief'],'Project Consultant')
 def test_workflow(self):self.assertIn('finance',workflow(self.s));self.assertIn('brand_bible',workflow(self.s))
 def test_permission(self):
  with self.assertRaises(ValueError):commit(self.s,'strategy',{},'Creative Director')
 def test_dependencies(self):
  with self.assertRaises(ValueError):commit(self.s,'creative',{},'Creative Director')
 def test_finance(self):self.assertEqual(finance([{'quantity':2,'unit_cost_twd':60}],100)['remaining_twd'],-20)
 def test_lock(self):
  commit(self.s,'strategy',{'positioning':'A'},'Strategy Planner');decide(self.s,'strategy','positioning','A')
  with self.assertRaises(ValueError):commit(self.s,'strategy',{'positioning':'B'},'Strategy Planner')
 def test_resume(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x.json';save(self.s,p);self.assertEqual(next_module(load(p)),'strategy')
 def test_export(self):self.assertIn('AI Creative Agency',html_export(self.s))
 def test_quality(self):self.assertEqual(quality(self.s)['status'],'REVIEW_REQUIRED')
if __name__=='__main__':unittest.main(verbosity=2)
