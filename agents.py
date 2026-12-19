import json,time,re

# Reserve a small TPM margin without changing output limits.
TPM_LIMIT=8000
TPM_MARGIN=512
MAX_WAIT=180

def quota_number(text,label):
 match=re.search(r"(?:^|\|)\s*"+label+r"=([0-9,]+)",text)
 return int(match.group(1).replace(",","")) if match else None

from agency_core import AGENTS,dependencies,workflow
PROMPTS={'Project Consultant':'辨識活動、品牌、跨媒介需求；主動詢問缺漏，不虛構事實。單次活動視覺不等同品牌企劃。明確區分使用者要求、建議與未知事項；超出服務範圍時在 unanswered_questions 中說明並請使用者澄清，不要強行分類。','Strategy Planner':'建立定位、受眾、策略及品牌規範。','Creative Director':'遵守品牌及創意 Bible，提出一致的跨媒介創意。不可把待確認授權寫成已取得；不得將自行設計宣傳素材誤解為要求自製交換物品。','Execution Planner':'建立可執行時程、資源及估算成本。','Quality Reviewer':'檢查需求、財務、可行性與跨媒介一致性，分級 Critical/Major/Minor/Suggestion。'}
SCHEMAS={'brief':{'project_name':'文字','project_types':['activity','brand','cross_media'],'target_audience':'文字','objectives':['文字'],'budget_twd':'整數或 null','requirements':['文字'],'constraints':['文字'],'unanswered_questions':['文字'],'conditions':{'participants_min':'整數或 null','participants_max':'整數或 null','location':'文字或 null','duration':'文字或 null','event_date':'文字或 null','brand_positioning':'文字或 null','price_range':'文字或 null','other_constraints':'文字或 null'}},'strategy':{'positioning':'文字','audience_analysis':'文字','value_proposition':'文字','strategies':['文字'],'success_indicators':['文字']},'brand_bible':{'positioning':'文字','values':['文字'],'personality':['文字'],'tone_of_voice':'文字','visual_identity':{},'restrictions':['文字']},'creative_bible':{'concept':'文字','narrative':'文字','mood':['文字'],'color_palette':['文字'],'visual_style':'文字','creative_rules':['文字'],'forbidden_elements':['文字']},'creative':{'concept':'文字','campaign_name':'文字','slogan':'文字','proposals':['文字'],'media_applications':['文字'],'image_prompt':'文字'},'execution':{'timeline':['文字'],'tasks':['文字'],'resources':['文字'],'staffing':['文字'],'contingency_plans':['文字']},'finance':{'items':[{'name':'文字','quantity':1,'unit_cost_twd':100,'assumption':'估算依據'}],'assumptions':['文字'],'financial_risks':['文字']},'review':{'summary':'文字','issues':[{'module':'brief/strategy/brand_bible/creative_bible/creative/execution/finance（必須是單一英文 ID）','category':'中文問題分類','severity':'Critical/Major/Minor/Suggestion','description':'文字','recommendation':'文字'}],'strengths':['文字']}}
def duration(v):
 try:return float(v)
 except (ValueError,TypeError):return sum(float(n)*{'ms':.001,'s':1,'m':60,'h':3600}[u] for n,u in re.findall(r'(\d+(?:\.\d+)?)(ms|s|m|h)',str(v or '')))

def api_diagnostic(e):
 status=getattr(e,'status_code',None)
 body=getattr(e,'body',None)
 detail=body.get('error',body) if isinstance(body,dict) else {}
 if not isinstance(detail,dict):detail={}
 code=detail.get('code')
 allowed={'rate_limit_exceeded','context_length_exceeded','json_validate_failed','invalid_request_error','invalid_api_key','model_not_found','model_decommissioned','request_too_large','insufficient_quota','invalid_value','invalid_parameter','internal_server_error'}
 code=code if isinstance(code,str) and code in allowed else 'unknown'
 message=detail.get('message','')
 message=message if isinstance(message,str) else ''
 # Extract only numeric quota fields; never display raw API messages or request data.
 quota=[]
 for label in ('Limit','Used','Requested'):
  match=re.search(r'\b'+label+r'\s*[:=]?\s*([0-9][0-9,]{0,14})\b',message,re.I)
  if match:quota.append(label+'='+match.group(1))
 headers=getattr(getattr(e,'response',None),'headers',{}) or {}
 for name in ('retry-after','x-ratelimit-remaining-tokens','x-ratelimit-remaining-requests','x-ratelimit-reset-tokens','x-ratelimit-reset-requests'):
  value=str(headers.get(name,''))
  if value and re.fullmatch(r'[0-9. smh]{1,40}',value):quota.append(name+'='+value)
 kind=''
 for term in ('tokens per minute','tokens per day','requests per minute','requests per day','request too large','context length'):
  if term in message.lower():kind=term;break
 return 'HTTP '+str(status)+' | code='+code+(' | '+kind if kind else '')+(' | '+' | '.join(quota) if quota else '')


# Estimates are deliberately conservative, not an exact Groq tokenizer.
def estimate_tokens(value):
 text=value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,separators=(',',':'))
 return len(re.findall(r'[^\x00-\x7f]',text))+((len(re.sub(r'[^\x00-\x7f]','',text))+2)//3)

def compact(value,cap):
 if isinstance(value,str):
  if estimate_tokens(value)<=cap:return value
  lo,hi=0,len(value)
  while lo<hi:
   mid=(lo+hi+1)//2
   if estimate_tokens(value[:mid])<=max(0,cap-18):lo=mid
   else:hi=mid-1
  return value[:lo]+' [內容節錄]'
 if isinstance(value,list):
  return [compact(v,max(24,cap//max(1,len(value)))) for v in value]
 if isinstance(value,dict):
  return {k:compact(v,max(24,cap//max(1,len(value)))) for k,v in value.items()}
 return value

def budget_messages(agent,task,context,schema,feedback_error,ceiling):
 system=PROMPTS[agent]+' 使用繁體中文，僅輸出 JSON。未知資料標記假設。以 context 中的最新 conditions 結構化已確認條件優先於歷史需求文字，勿把過時數值帶入新成果。節錄內容不得視為完整證據；缺少資訊請標記待確認。'
 output=5000 if task.startswith(('finance','review')) else 3000
 minimum=2500 if task.startswith(('finance','review')) else 1800
 ctx=dict(context)
 def messages():
  return [{'role':'system','content':system},{'role':'user','content':json.dumps({'task':task,'context':ctx,'format':schema,'previous_error':feedback_error},ensure_ascii=False,separators=(',',':'))}]
 def cost():return sum(estimate_tokens(m['content']) for m in messages())+80
 # Never alter stored state. Keep current conditions, feedback, requirements,
 # constraints, approved decisions, and finance resource inputs intact.
 for key in ('previous_version','interview','request','brief','dependencies'):
  if cost()+output<=ceiling:break
  if key not in ctx:continue
  if key=='brief' and isinstance(ctx[key],dict):
   ctx[key]={k:(v if k in ('requirements','constraints','conditions','budget_twd','objectives') else compact(v,180)) for k,v in ctx[key].items()}
  elif key=='dependencies' and isinstance(ctx[key],dict):
   ctx[key]={k:compact(v,700 if k in ('brand_bible','creative_bible') else 500) for k,v in ctx[key].items()}
  else:ctx[key]=compact(ctx[key],350 if key=='request' else 180)
 if ceiling<TPM_LIMIT-TPM_MARGIN:
  output=max(minimum,output-(TPM_LIMIT-TPM_MARGIN-ceiling)//2)
 if cost()+output>ceiling:output=max(minimum,min(output,ceiling-cost()))
 if cost()+output>ceiling:
  raise RuntimeError('Token 預算不足：保留必要條件及最低輸出額度後仍超限；請縮短需求或分段企劃。')
 return messages(),output

class API:
 def __init__(self,key):
  from groq import Groq
  self.client=Groq(api_key=key,max_retries=0,timeout=60); self.next=0; self.logs=[]
 def call(self,agent,task,context,schema):
  from groq import RateLimitError,APIStatusError
  error=''
  feedback_error=''
  ceiling=TPM_LIMIT-TPM_MARGIN
  for attempt in range(3):
   wait=max(0,self.next-time.monotonic())
   if wait>180:raise RuntimeError('額度等待過長，請稍後續跑'+('：'+error if error else ''))
   time.sleep(wait); start=time.monotonic()
   try:
    messages,output=budget_messages(agent,task,context,schema,feedback_error,ceiling)
    raw=self.client.chat.completions.with_raw_response.create(model='openai/gpt-oss-120b',messages=messages,response_format={'type':'json_object'},max_completion_tokens=output)
    r=raw.parse(); self.logs.append({'agent':agent,'tokens':r.usage.total_tokens,'seconds':round(time.monotonic()-start,2)}); h=raw.headers
    try: remaining=int(h.get('x-ratelimit-remaining-tokens') or '99999')
    except (ValueError,TypeError): remaining=99999
    if remaining<TPM_LIMIT-TPM_MARGIN:self.next=time.monotonic()+max(65,duration(h.get('x-ratelimit-reset-tokens'))+2)
    if getattr(r.choices[0],'finish_reason',None)=='length':
     raise RuntimeError('輸出達到 Token 上限，未採用截斷成果；請精簡輸入後再試。')
    data=json.loads(r.choices[0].message.content)
    if not isinstance(data,dict):raise ValueError('輸出根節點不是 JSON object')
    missing=set(schema)-set(data)
    if missing:raise ValueError('缺少輸出欄位：'+', '.join(sorted(missing)))
    if task.startswith('finance'):
     from agency_core import finance
     if not isinstance(data['items'],list) or not data['items']:raise ValueError('items 必須是非空陣列')
     finance(data['items'],context.get('budget_twd'))
    return data
   except RateLimitError as e:
    error=api_diagnostic(e); print('Groq API: '+error,flush=True)
    headers=getattr(getattr(e,'response',None),'headers',{}) or {}
    requested=quota_number(error,'Requested'); limit=quota_number(error,'Limit')
    if 'request too large' in error or 'tokens per day' in error or 'requests per day' in error:break
    if 'tokens per minute' in error:
     if requested is not None and requested>(limit or TPM_LIMIT):
      ceiling-=requested-(limit or TPM_LIMIT)+TPM_MARGIN
      continue
     # A near-limit request needs a nearly full bucket. Wait a full minute
     # rather than repeatedly retrying at the edge of the available quota.
     delay=max(65,duration(headers.get('retry-after')),duration(headers.get('x-ratelimit-reset-tokens'))+2)
    else:
     delay=max(1,duration(headers.get('retry-after')) or 65)+2
    self.next=time.monotonic()+delay
    if delay>MAX_WAIT:break
   except APIStatusError as e:
    error=api_diagnostic(e); print('Groq API: '+error,flush=True)
    if getattr(e,'status_code',None)==413 and ('tokens per minute' in error or 'request too large' in error):
     requested=quota_number(error,'Requested'); limit=quota_number(error,'Limit') or TPM_LIMIT
     ceiling-=max(TPM_MARGIN,(requested or limit)-limit+TPM_MARGIN)
     continue
    if getattr(e,'status_code',None) not in (408,500,502,503,504):break
    self.next=time.monotonic()+2
   except RuntimeError as e:
    if str(e).startswith(('輸出達到 Token 上限','Token 預算不足')):raise
    error=type(e).__name__
   except (ValueError,KeyError,TypeError) as e:
    error=type(e).__name__+'：輸出格式或欄位驗證失敗'
    feedback_error=error
   except Exception as e:error=type(e).__name__
  raise RuntimeError('生成失敗：'+error)
 def generate(self,s,m,feedback=''):
  needed=set(dependencies(s,m))|{'brand_bible','creative_bible'}
  ctx={'request':s['request'],'brief':s['brief'],'interview':s['interview'],'dependencies':{k:v['content'] for k,v in s['modules'].items() if k in needed and k!=m and v['status']=='completed'},'approved':[d for d in s['decisions'].values() if d['status']=='approved'],'feedback':feedback,'previous_version':s['modules'].get(m,{}).get('content',{})}
  from controller import conditions
  ctx['conditions']=conditions(s)
  if m=='finance':
   ctx={'conditions':conditions(s),'budget_twd':s['brief'].get('budget_twd'),'requirements':s['brief'].get('requirements',[]),'constraints':s['brief'].get('constraints',[]),'execution_resources':s['modules'].get('execution',{}).get('content',{}).get('resources',[]),'approved':ctx['approved'],'feedback':feedback}
   task='finance：依執行資源估價，僅回傳包含 items、assumptions、financial_risks 三個英文鍵的 JSON object。items 逐筆列出真實成本項目，不把小計、總額、剩餘預算或免費工具當作支出重複計入。付款手續費等額外必要成本也要列入。quantity 與 unit_cost_twd 必須是非負 JSON 整數（不得使用字串、逗號、貨幣符號、小數或 null）。無法確認的價格標記估算依據，不假稱已詢價。不要輸出計算過的總額，交由 Python 驗證。'
   return self.call(AGENTS[m],task,ctx,SCHEMAS[m])
  if m=='review':
   from agency_core import normalize_issue
   task='review：逐一核對所有模組與原始需求、已確認決策、跨模組矛盾、未知預算與授權狀態。每筆 issue.module 必須使用 context.allowed_modules 的實際英文 ID，而非中文分類；中文分類放 category。勿以待確認等同已取得。'
   ctx['dependencies']={k:v['content'] for k,v in s['modules'].items() if k not in ('review','final') and v['status']=='completed'}
   ctx['allowed_modules']=[x for x in workflow(s) if x not in ('review','final')]
   data=self.call(AGENTS[m],task,ctx,SCHEMAS[m]);data['issues']=[normalize_issue(s,i) for i in data['issues'] if isinstance(i,dict)];return data
  return self.call(AGENTS[m],m,ctx,SCHEMAS[m])
