"""Deterministic workflow controller. No model calls or destructive data replacement."""
import copy,re
from agency_core import workflow,dependencies

FIELDS={
 'budget_twd':'總預算上限','target_audience':'目標受眾',
 'participants_min':'最少人數','participants_max':'最多人數',
 'location':'地點','duration':'活動時間','event_date':'預計日期',
 'brand_positioning':'品牌定位','price_range':'價格區間',
 'other_constraints':'其他已知限制',
}
def visible_fields(s):
 types=s.get('brief',{}).get('project_types',[])
 fields=['budget_twd','target_audience']
 if 'activity' in types:fields+=['participants_min','participants_max','location','duration','event_date']
 if 'brand' in types:fields+=['brand_positioning','price_range']
 return fields+['other_constraints']
def infer_legacy(s,brief):
 """Only extract explicit patterns from user input, not invented values."""
 text='\n'.join([s.get('request','')]+list(s.get('interview',[])))
 d={'budget_twd':brief.get('budget_twd'),'target_audience':brief.get('target_audience','')}
 match=re.search(r'(\d+)\s*(?:至|到|[-–‑～~])\s*(\d+)\s*人',text)
 if match:d.update(participants_min=int(match[1]),participants_max=int(match[2]))
 match=re.search(r'在\s*([^，。、\n]{1,18}?)\s*舉辦',text)
 if match:d['location']=match[1].strip()
 match=re.search(r'(\d+)\s*(?:至|到|[-–‑～~])\s*(\d+)\s*小時',text)
 if match:d['duration']=match[1]+'–'+match[2]+' 小時'
 match=re.search(r'(20\d{2}\s*年初)',text)
 if match:d['event_date']=match[1].replace(' ','')+'（日期待定）'
 return d
def conditions(s):
 b=s.get('brief',{})
 d=infer_legacy(s,b)
 d.update(b.get('conditions') or {})
 # Root values are canonical for compatibility with earlier modules.
 if 'budget_twd' in b:d['budget_twd']=b['budget_twd']
 if 'target_audience' in b:d['target_audience']=b['target_audience']
 return {k:d.get(k) for k in visible_fields(s)}
def validate(values):
 for k in ('budget_twd','participants_min','participants_max'):
  v=values.get(k)
  if v is not None and (type(v)!=int or v < (0 if k=='budget_twd' else 1)):raise ValueError(FIELDS[k]+' 必須是有效整數，未知可留空')
 a,b=values.get('participants_min'),values.get('participants_max')
 if a is not None and b is not None and a>b:raise ValueError('最少人數不可大於最多人數')
 for k,v in values.items():
  if k not in FIELDS:raise ValueError('不支援的條件欄位')
  if k not in ('budget_twd','participants_min','participants_max') and v is not None and (not isinstance(v,str) or len(v)>3000):raise ValueError(FIELDS[k]+' 格式錯誤')
def descendants(s,roots):
 result=set(roots)
 for m in workflow(s):
  if set(dependencies(s,m))&result:result.add(m)
 return [m for m in workflow(s) if m in result]
def plan_conditions(s,proposal):
 old=conditions(s);new={**old,**proposal};validate(new)
 def norm(v):return None if v=='' else v
 new={k:norm(v) for k,v in new.items()};old={k:norm(v) for k,v in old.items()}
 diff={k:{'before':old.get(k),'after':v} for k,v in new.items() if old.get(k)!=v}
 roots=set()
 for k in diff:
  if k=='budget_twd':
   roots.add('execution')
   # Earlier content with explicit monetary values may need refresh, not only expenses.
   amount=old.get(k)
   if type(amount)==int and amount>0:
    candidates={str(amount),f'{amount:,}'}
    for m in ('strategy','brand_bible','creative_bible','creative'):
     blob=str(s.get('modules',{}).get(m,{}).get('content',{}))
     if any(re.search(r'(?<!\d)'+re.escape(a)+r'(?!\d)',blob) for a in candidates) and m in workflow(s):roots.add(m)
  elif k in ('location','duration','event_date'):roots.add('execution')
  else:roots.add('strategy')
 # Date/location/duration may also appear directly in strategy or creative; conservatively refresh those that repeat old values.
 for k in ('location','duration','event_date'):
  if k in diff and isinstance(old.get(k),str) and old[k]:
   for m in ('strategy','brand_bible','creative_bible','creative'):
    if m in workflow(s) and old[k] in str(s.get('modules',{}).get(m,{}).get('content',{})):roots.add(m)
 affected=descendants(s,roots)
 return {'diff':diff,'conditions':new,'affected':affected}
def apply_conditions(s,proposal):
 if s.get('modules',{}).get('brief',{}).get('status')!='completed':raise ValueError('請先確認 Brief')
 plan=plan_conditions(s,proposal)
 if not plan['diff']:return plan
 old=copy.deepcopy(s['modules']['brief'])
 new=copy.deepcopy(s['brief']);new['conditions']=plan['conditions']
 new['budget_twd']=plan['conditions'].get('budget_twd');new['target_audience']=plan['conditions'].get('target_audience') or ''
 s['brief']=new;s['brief_draft']=copy.deepcopy(new)
 s['modules']['brief']={'status':'completed','version':old.get('version',0)+1,'content':copy.deepcopy(new),'history':old.get('history',[])+[{'version':old.get('version',0),'content':old['content']}]}
 for m in plan['affected']:
  if m in s['modules']:s['modules'][m]['status']='stale'
  s.get('drafts',{}).pop(m,None)
 s.setdefault('condition_events',[]).append(copy.deepcopy(plan))
 return plan
def decision_plan(s,m,key,value):
 current=s['modules'].get(m,{}).get('content',{}).get(key)
 return [] if current==value else descendants(s,[m])
def decision_snapshot(s,topic):
 return {'topic':topic,'previous':copy.deepcopy(s['decisions'].get(topic)),
         'versions':{m:r.get('version',0) for m,r in s['modules'].items()},
         'statuses':{m:r.get('status') for m,r in s['modules'].items()},
         'drafts':copy.deepcopy(s.get('drafts',{}))}
def undo_latest(s):
 events=s.get('decision_events',[])
 if not events:raise ValueError('這個 Checkpoint 沒有可安全撤銷的新版決策紀錄。')
 event=events[-1]
 current={m:r.get('version',0) for m,r in s['modules'].items()}
 if current!=event['versions']:raise ValueError('決策後已有模組更新，不能回復舊狀態，請使用備份或另行修改。')
 topic=event['topic']
 if s['decisions'].get(topic)!=event.get('after'):raise ValueError('決策狀態已改變，無法安全撤銷。')
 if event['previous'] is None:s['decisions'].pop(topic,None)
 else:s['decisions'][topic]=event['previous']
 for m,status in event['statuses'].items():s['modules'][m]['status']=status
 s['drafts']=event['drafts'];events.pop()
 return topic
