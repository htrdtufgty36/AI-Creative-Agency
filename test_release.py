import unittest,copy
from agency_core import *
from controller import conditions,apply_conditions,plan_conditions,undo_latest
from exporters import markdown,html_export,format_twd
class ReleaseTests(unittest.TestCase):
 def setUp(self):
  self.s=new_state('我想在台北舉辦小卡交換活動，20 至 30 人，3至4小時。')
  self.s['interview']=['預計2027年初舉辦']
  commit(self.s,'brief',{'project_types':['activity','cross_media'],'project_name':'交換活動','budget_twd':15000,'target_audience':'粉絲'},AGENTS['brief'])
  for m in workflow(self.s):
   if m in ('brief','final'):continue
   d={'concept':'共同交流','campaign_name':'原名'} if m not in ('finance','review') else {'items':[{'name':'場地','quantity':1,'unit_cost_twd':3000}]} if m=='finance' else {'issues':[]}
   commit(self.s,m,d,AGENTS[m])
 def test_extract_legacy(self):
  c=conditions(self.s);self.assertEqual((c['participants_min'],c['participants_max']),(20,30));self.assertEqual(c['location'],'台北');self.assertEqual(c['duration'],'3–4 小時')
 def test_budget_change(self):
  s=self.s;start=copy.deepcopy(s['modules']);plan=apply_conditions(s,{'budget_twd':20000})
  self.assertEqual(plan['affected'],['execution','finance','review','final'])
  self.assertEqual(s['brief']['budget_twd'],20000)
  self.assertEqual(s['modules']['creative'],start['creative'])
  for m in ('execution','finance','review'):
   self.assertEqual(s['modules'][m]['status'],'stale');self.assertEqual(s['modules'][m]['content'],start[m]['content'])
  self.assertEqual(s['modules']['brief']['version'],2);self.assertEqual(next_module(s),'execution')
 def test_changed_people(self):
  plan=apply_conditions(self.s,{'participants_max':40})
  self.assertIn('strategy',plan['affected']);self.assertIn('creative',plan['affected'])
 def test_no_change(self):
  old=copy.deepcopy(self.s);self.assertEqual(apply_conditions(self.s,{'budget_twd':15000})['diff'],{});self.assertEqual(old,self.s)
 def test_invalid_atomic(self):
  old=copy.deepcopy(self.s)
  with self.assertRaises(ValueError):apply_conditions(self.s,{'participants_min':50})
  self.assertEqual(old,self.s)
 def test_undo(self):
  old=copy.deepcopy(self.s['modules']);decide(self.s,'creative','campaign_name','CaratLab')
  self.assertEqual(self.s['modules']['creative']['status'],'stale')
  undo_latest(self.s);self.assertEqual(self.s['modules'],old);self.assertFalse(self.s['decisions'])
 def test_undo_after_commit(self):
  decide(self.s,'creative','campaign_name','CaratLab')
  stage(self.s,'creative',{'campaign_name':'CaratLab'})
  with self.assertRaises(ValueError):undo_latest(self.s)
 def test_condition_change_prevents_unsafe_undo(self):
  decide(self.s,'creative','campaign_name','CaratLab');apply_conditions(self.s,{'budget_twd':20000})
  with self.assertRaises(ValueError):undo_latest(self.s)
 def test_money_format(self):
  self.assertEqual(format_twd('費用 15000元、2000 TWD、300-500元'),'費用 NT$15,000、NT$2,000、NT$300–500')
  apply_conditions(self.s,{'budget_twd':20000})
  self.assertIn('NT$20,000',markdown(self.s));self.assertIn('共享條件',html_export(self.s))
 def test_old_review_stale(self):
  commit(self.s,'review',{'issues':[{'module':'finance','severity':'Critical','description':'過時項目'}]},AGENTS['review'])
  apply_conditions(self.s,{'budget_twd':20000})
  self.assertNotIn('過時項目',[i['description'] for i in quality(self.s)['issues']])
if __name__=='__main__':unittest.main()
