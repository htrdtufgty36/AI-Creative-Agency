import unittest
from agency_core import *
from exporters import html_export,markdown
class Integration(unittest.TestCase):
 def setUp(self):
  self.s=new_state('交換活動')
  commit(self.s,'brief',{'project_name':'活動','project_types':['activity','cross_media'],'budget_twd':15000},AGENTS['brief'])
 def full(self):
  for m in workflow(self.s):
   if m in ('brief','review','final'):continue
   data={'concept':'test'} if m!='finance' else {'items':[{'name':'場地','quantity':1,'unit_cost_twd':4000,'assumption':'預估'}]}
   commit(self.s,m,data,AGENTS[m])
 def test_old_checkpoint(self):
  old={k:v for k,v in self.s.items() if k not in ('drafts','schema_version')}
  out=restore(old);self.assertEqual(out['schema_version'],3);self.assertEqual(out['modules'],old['modules'])
 def test_old_chinese_issue(self):
  self.full();commit(self.s,'review',{'issues':[{'module':'預算與財務','severity':'Critical','description':'缺少費用'}]},AGENTS['review'])
  self.assertEqual(revision_issues(self.s,'finance')[0]['category'],'預算與財務')
  self.assertEqual(quality(self.s)['status'],'NEEDS_REVISION')
  with self.assertRaises(ValueError):commit(self.s,'final',{},AGENTS['final'])
 def test_manual_draft(self):
  self.s['mode']='manual'
  self.assertEqual(stage(self.s,'strategy',{'positioning':'A'}),'draft')
  self.assertNotIn('strategy',self.s['modules'])
  accept_draft(self.s,'strategy');self.assertEqual(self.s['modules']['strategy']['status'],'completed')
 def test_permissions(self):
  self.s['permissions']['strategy:positioning']=True
  self.assertEqual(stage(self.s,'strategy',{'positioning':'A'}),'draft')
  with self.assertRaises(ValueError):accept_draft(self.s,'strategy')
  decide(self.s,'strategy','positioning','B');accept_draft(self.s,'strategy')
  self.assertEqual(self.s['modules']['strategy']['content']['positioning'],'B')
 def test_lock_on_regenerate(self):
  commit(self.s,'strategy',{'positioning':'A'},AGENTS['strategy']);decide(self.s,'strategy','positioning','A')
  stage(self.s,'strategy',{'positioning':'B'})
  self.assertEqual(self.s['modules']['strategy']['content']['positioning'],'A')
 def test_revision_invalidates(self):
  self.full();commit(self.s,'review',{'issues':[{'module':'預算與財務','severity':'Critical','description':'調整費用'}]},AGENTS['review'])
  stage(self.s,'finance',{'items':[{'name':'場地','quantity':1,'unit_cost_twd':4200}]},True)
  self.assertEqual(self.s['revision_count'],1);self.assertEqual(self.s['modules']['review']['status'],'stale')
  self.assertEqual(self.s['modules']['execution']['status'],'completed')
 def test_zero_unknown(self):
  self.full();commit(self.s,'finance',{'items':[{'name':'版權','quantity':1,'unit_cost_twd':0,'assumption':'待確認'}]},AGENTS['finance'])
  commit(self.s,'review',{'issues':[]},AGENTS['review'])
  self.assertEqual(quality(self.s)['status'],'NEEDS_REVISION')
 def test_final(self):
  self.full();commit(self.s,'review',{'issues':[]},AGENTS['review']);commit(self.s,'final',{'completion_status':'READY_FOR_CONFIRMATION'},AGENTS['final'])
  self.assertEqual(self.s['modules']['final']['status'],'completed')
 def test_report(self):
  self.full();h=html_export(self.s);m=markdown(self.s)
  self.assertIn('NT$4,000',h);self.assertIn('NT$15,000',m);self.assertIn('<colgroup>',h);self.assertNotIn('~~~json',m)
 def test_unknown_mapping(self):
  self.assertEqual(normalize_issue(self.s,{'module':'未知分類','severity':'Major'})['module'],'unassigned')
if __name__=='__main__':unittest.main()
