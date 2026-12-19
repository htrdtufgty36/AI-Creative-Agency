    if remaining<4000:self.next=time.monotonic()+duration(h.get('x-ratelimit-reset-tokens'))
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
    delay=max(1,duration(headers.get('retry-after')) or 65)+2
    self.next=time.monotonic()+delay
    if 'request too large' in error or 'tokens per day' in error or 'requests per day' in error or delay>180:break
   except APIStatusError as e:
    error=api_diagnostic(e); print('Groq API: '+error,flush=True)
    if getattr(e,'status_code',None) not in (408,500,502,503,504):break
    self.next=time.monotonic()+2
   except (ValueError,KeyError,TypeError) as e:error=type(e).__name__+'：'+str(e)[:180]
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
   ctx['allowed_modules']=[x for x in workflow(s) if x not in ('review','final')]
   data=self.call(AGENTS[m],task,ctx,SCHEMAS[m]);data['issues']=[normalize_issue(s,i) for i in data['issues'] if isinstance(i,dict)];return data
