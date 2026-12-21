import json, os, uuid, copy
from decimal import Decimal
from pathlib import Path
ORDER=['brief','strategy','brand_bible','creative_bible','creative','execution','finance','review','final']
AGENTS={'brief':'Project Consultant','strategy':'Strategy Planner','brand_bible':'Strategy Planner','creative_bible':'Creative Director','creative':'Creative Director','execution':'Execution Planner','finance':'Execution Planner','review':'Quality Reviewer','final':'Controller'}
def new_state(request):
 return {'id':str(uuid.uuid4()),'request':request,'brief':{},'modules':{},'decisions':{},'mode':'balanced','permissions':{},'revision_count':0,'interview':[],'logs':[],'drafts':{},'schema_version':3,'condition_events':[],'decision_events':[]}
ALIASES={'版權授權':'creative','預算與財務':'finance','活動日期與場地確定':'execution','保險與許可':'execution','防疫措施':'execution','志工分工與培訓':'execution','跨媒介視覺一致性':'creative','報名費設定':'finance'}
def normalize_issue(s,i):
 out=dict(i); raw=str(out.get('module',''))
 out['category']=out.get('category',raw)
 target=raw if raw in workflow(s) else ALIASES.get(raw)
 out['module']=target if target in workflow(s) and target not in ('review','final') else 'unassigned'
 if out.get('severity') not in ('Critical','Major','Minor','Suggestion'):out['severity']='Major'
 return out
def restore(obj):
 if not isinstance(obj,dict) or not {'id','request','brief','modules','decisions'}<=set(obj):raise ValueError('Checkpoint 格式無效')
 import re
 if not isinstance(obj['id'],str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',obj['id']):raise ValueError('Checkpoint ID 無效')
 if any(not isinstance(obj[k],dict) for k in ('brief','modules','decisions')):raise ValueError('Checkpoint 欄位格式無效')
 defaults=new_state(obj['request'])
 defaults.update(copy.deepcopy(obj));defaults['schema_version']=3
 return defaults
def workflow(s):
 t=s['brief'].get('project_types',[]); return [m for m in ORDER if (m!='brand_bible' or 'brand' in t) and (m!='finance' or 'activity' in t)]
def dependencies(s,m):
 d={'brief':[],'strategy':['brief'],'brand_bible':['strategy'],'creative_bible':['strategy']+(['brand_bible'] if 'brand_bible' in workflow(s) else []),'creative':['creative_bible'],'execution':['strategy','creative'],'finance':['execution'],'review':[x for x in workflow(s) if x not in ('review','final')],'final':['review']}; return d[m]
def invalidate(s,m):
 affected={m}
 for x in workflow(s):
  if any(d in affected for d in dependencies(s,x)): affected.add(x)
 for x in affected-{m}:
  if x in s['modules']: s['modules'][x]['status']='stale'
  s.get('drafts',{}).pop(x,None)
 return sorted(affected-{m})
def commit(s,m,data,agent):
 if m=='final' and quality(s)['status']!='READY_FOR_CONFIRMATION':raise ValueError('仍有重大問題，不可正式結案')
 if AGENTS[m]!=agent or m not in workflow(s): raise ValueError('模組權限錯誤')
 if any(s['modules'].get(d,{}).get('status')!='completed' for d in dependencies(s,m)): raise ValueError('前置模組未完成')
 for d in s['decisions'].values():
  if d['module']==m:
   if d['status']!='approved': raise ValueError('尚有待確認決策')
   if any(data.get(k)!=v for k,v in d['selected'].items()): raise ValueError('不得覆寫已確認設定')
 old=s['modules'].get(m,{}); history=old.get('history',[])+([{'version':old['version'],'content':old['content']}] if 'content' in old else [])
 s['modules'][m]={'status':'completed','version':old.get('version',0)+1,'content':data,'history':history}
 if m=='brief': s['brief']=data
 invalidate(s,m)
def finance(items,budget):
 if budget is not None and (type(budget)!=int or budget<0): raise ValueError('預算不合法')
 rows=[]
 for i in items:
  q,p=i['quantity'],i['unit_cost_twd']
  if type(q)!=int or type(p)!=int or min(q,p)<0: raise ValueError('成本不合法')
  rows.append({**i,'subtotal_twd':int(Decimal(q)*Decimal(p))})
 total=sum(i['subtotal_twd'] for i in rows); return {'items':rows,'total_cost_twd':total,'budget_twd':budget,'remaining_twd':None if budget is None else budget-total,'status':'BUDGET_UNKNOWN' if budget is None else 'OVER_BUDGET' if total>budget else 'WITHIN_BUDGET'}
def quality(s):
 issues=[]
 def add(m,severity,description): issues.append(dict(module=m,severity=severity,description=description,source='rule'))
 for m in workflow(s):
  if m not in ('review','final') and s['modules'].get(m,{}).get('status')!='completed': add(m,'Major','模組尚未完成')
 for d in s['decisions'].values():
  if d['status']!='approved': add(d['module'],'Major','待確認決策')
  elif any(s['modules'].get(d['module'],{}).get('content',{}).get(k)!=v for k,v in d['selected'].items()): add(d['module'],'Critical','已確認設定不一致')
 if 'finance' in workflow(s) and 'finance' in s['modules']:
  try:
   f=finance(s['modules']['finance']['content']['items'],s['brief'].get('budget_twd'))
   if f['status']=='OVER_BUDGET': add('finance','Critical','預算超支')
   if not f['items'] or f['status']=='BUDGET_UNKNOWN': add('finance','Major','成本或預算缺漏')
   if any(i['unit_cost_twd']==0 and any(x in str(i.get('assumption','')) for x in ('待確認','未確定','未知','未定')) for i in f['items']):add('finance','Major','有待確認費用暫列零元，未超支不等於最終預算已確認')
  except (KeyError,ValueError,TypeError): add('finance','Critical','財務格式錯誤')
 r=s['modules'].get('review',{}); issues += [{**normalize_issue(s,i),'source':'AI'} for i in r.get('content',{}).get('issues',[]) if isinstance(i,dict) and r.get('status')=='completed']
 return {'issues':issues,'status':'REVIEW_REQUIRED' if r.get('status')!='completed' else 'NEEDS_REVISION' if any(i['severity'] in ('Critical','Major') for i in issues) else 'READY_FOR_CONFIRMATION'}
def save(s,path):
 p=Path(path); p.parent.mkdir(parents=True,exist_ok=True); tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf8'); os.replace(tmp,p)
def load(path): return json.loads(Path(path).read_text(encoding='utf8'))
def next_module(s):
 for m in workflow(s):
  if m not in s.get('drafts',{}) and (m!='final' or quality(s)['status']=='READY_FOR_CONFIRMATION') and s['modules'].get(m,{}).get('status')!='completed' and all(s['modules'].get(d,{}).get('status')=='completed' for d in dependencies(s,m)) and not any(d['module']==m and d['status']!='approved' for d in s['decisions'].values()): return m
 return None
def decide(s,m,key,value):
 from controller import decision_snapshot
 topic=m+':'+key
 undo=decision_snapshot(s,topic)
 s['decisions'][m+':'+key]={'module':m,'status':'approved','selected':{key:value}}
 if m in s['modules'] and s['modules'][m].get('content',{}).get(key)!=value:
  s['modules'][m]['status']='stale';invalidate(s,m)
 undo['after']=copy.deepcopy(s['decisions'][topic]);s.setdefault('decision_events',[]).append(undo)
def gated_fields(s,m,data):
 return [k for k in data if s.get('permissions',{}).get(m+':'+k,False) and s['decisions'].get(m+':'+k,{}).get('status')!='approved']
def stage(s,m,data,revision=False):
 if m not in workflow(s) or any(s['modules'].get(d,{}).get('status')!='completed' for d in dependencies(s,m)):raise ValueError('前置模組未完成')
 data=copy.deepcopy(data)
 for d in s['decisions'].values():
  if d['module']==m and d['status']=='approved':data.update(d['selected'])
 for k in gated_fields(s,m,data):
  s['decisions'].setdefault(m+':'+k,{'module':m,'status':'pending','selected':{}})
 if (m not in ('brief','review','final') and s.get('mode')=='manual') or any(d['module']==m and d['status']!='approved' for d in s['decisions'].values()):
  s.setdefault('drafts',{})[m]={'content':data,'revision':revision}
  if m in s['modules']:s['modules'][m]['status']='stale'
  invalidate(s,m);return 'draft'
 commit(s,m,data,AGENTS[m])
 if revision:s['revision_count']+=1
 s.setdefault('drafts',{}).pop(m,None)
 return 'completed'
def accept_draft(s,m):
 draft=s.get('drafts',{}).get(m)
 if not draft:raise ValueError('沒有待確認草稿')
 data=copy.deepcopy(draft['content'])
 for d in s['decisions'].values():
  if d['module']==m and d['status']=='approved':data.update(d['selected'])
 if draft.get('revision') and s['revision_count']>=2:raise ValueError('已達局部修正上限')
 commit(s,m,data,AGENTS[m])
 if draft.get('revision'):s['revision_count']+=1
 del s['drafts'][m]
def revision_issues(s,target):
 if s['modules'].get('review',{}).get('status')!='completed':raise ValueError('請先完成最新品質審查')
 return [i for i in quality(s)['issues'] if i['module']==target and i['severity'] in ('Critical','Major')]

