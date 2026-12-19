import os,json,tempfile,html
from pathlib import Path
import streamlit as st
from agency_core import *
from agents import API,SCHEMAS
from controller import conditions,visible_fields,apply_conditions,validate as validate_conditions,decision_plan,undo_latest,FIELDS,decision_snapshot
from exporters import markdown,html_export,plain,label,MODULES,format_field,records_table
st.set_page_config(page_title='AI Creative Agency',page_icon='✦',layout='wide')
STEPS=['需求訪談','條件確認','策略與創意','執行與預算','品質審查','成果輸出']
st.markdown("""<style>
.block-container{max-width:1450px;padding-top:1.7rem;padding-bottom:3rem} [data-testid=stSidebar]{background:#e7eef5} [data-testid=stVerticalBlockBorderWrapper]{border-color:#dbe5ed!important;border-radius:13px} h1,h2,h3{color:#34536b} [data-testid=stSidebar] [role=radiogroup]{gap:6px}
.aca-table{overflow-x:auto;margin:12px 0 22px}.aca-table table{width:100%;border-collapse:collapse;min-width:690px;font-size:14px;table-layout:auto}.aca-table th{white-space:nowrap;background:#e7eef5;color:#34536b;font-weight:650;text-align:left}.aca-table td,.aca-table th{border-bottom:1px solid #dbe5ed;padding:10px 12px;vertical-align:top;word-break:normal;overflow-wrap:break-word}.aca-table tr:nth-child(even){background:rgba(130,130,160,.06)}.aca-table .num{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.aca-table .sev{white-space:nowrap}.aca-table .source{white-space:nowrap}
</style>""",unsafe_allow_html=True)

if 'state' not in st.session_state:st.session_state.state=new_state('')
s=st.session_state.state
st.sidebar.title('✦ AI Creative Agency')
st.sidebar.caption('你的企劃工作室')
try:key=st.secrets.get('Groq','')
except Exception:key=''
key=key or os.getenv('GROQ_API_KEY','')
if not key:key=st.sidebar.text_input('Groq API Key（本次工作階段）',type='password')
if key and ('api' not in st.session_state or st.session_state.get('api_key')!=key):
 st.session_state.api=API(key);st.session_state.api_key=key
path=Path(os.getenv('AGENCY_CHECKPOINT_DIR',tempfile.gettempdir()))/('agency_'+s['id']+'.json')
def persist():save(s,path)
def api():
 if not key:raise ValueError('請先設定 Groq 金鑰')
 return st.session_state.api
def call(m,feedback=''):
 a=api();n=len(a.logs)
 try:
  with st.spinner('AI 生成中，請稍候…'):return a.generate(s,m,feedback)
 finally:
  s['logs'].extend(a.logs[n:]);persist()
def execute(m,feedback='',revision=False):
 if any(s['modules'].get(d,{}).get('status')!='completed' for d in dependencies(s,m)):raise ValueError('請先完成前置模組')
 if m=='final':data={'completion_status':quality(s)['status']}
 else:data=call(m,feedback)
 if m=='finance':finance(data['items'],s['brief'].get('budget_twd'))
 stage(s,m,data,revision);persist()
def money(v):return '待確認' if v is None else f'NT${v:,}'
def table(headers,rows,widths=None,numeric=(),severity=()):
 e=html.escape
 cols='' if not widths else '<colgroup>'+''.join(f'<col style="width:{int(w)}%">' for w in widths)+'</colgroup>'
 def cell(v,i,head=False):
  tag='th' if head else 'td';cls='num' if i in numeric else 'sev' if i in severity else ''
  return f'<{tag} class="{cls}">{e(str(v))}</{tag}>'
 st.markdown('<div class="aca-table"><table>'+cols+'<thead><tr>'+''.join(cell(x,i,True) for i,x in enumerate(headers))+'</tr></thead><tbody>'+''.join('<tr>'+''.join(cell(x,i) for i,x in enumerate(r))+'</tr>' for r in rows)+'</tbody></table></div>',unsafe_allow_html=True)
def display(data,skip=(),depth=0):
 for k,v in data.items():
  if k in skip:continue
  st.markdown('**'+label(k)+'**')
  records=records_table(v)
  if records:
   headers,rows,numeric=records
   table(headers,rows,numeric=tuple(numeric))
  elif isinstance(v,list):
   for x in v:st.write('• '+plain(x))
  elif isinstance(v,dict):
   if not v:st.write('無')
   for a,b in v.items():
    if isinstance(b,(list,dict)):display({a:b},depth=depth+1)
    else:st.write(label(a)+'：'+format_field(a,b))
  else:st.write(format_field(k,v))
def optional_json(data,k):
 with st.expander('進階：結構化資料'):st.json(data)
def validate_brief(data):
 if not isinstance(data,dict) or not data.get('project_types') or not set(data['project_types'])<={'activity','brand','cross_media'}:raise ValueError('請確認至少一個支援的企劃類型')
 if data.get('budget_twd') is not None and (type(data['budget_twd'])!=int or data['budget_twd']<0):raise ValueError('預算不合法')
def draft_panel(m):
 d=s.get('drafts',{}).get(m)
 if not d:return
 st.warning('此草稿需要人工確認；尚未傳遞至下一模組。')
 display(d['content'])
 for k,v in d['content'].items():
  topic=m+':'+k
  if s['decisions'].get(topic,{}).get('status') in ('pending','deferred'):
   if st.button('確認 '+label(k),key='approve'+topic):decide(s,m,k,v);persist();st.rerun()
 if st.button('確認並提交模組',key='accept'+m):accept_draft(s,m);persist();st.rerun()
 if st.button('捨棄草稿',key='discard'+m):del s['drafts'][m];persist();st.rerun()
def module_panel(m):
 st.subheader(MODULES[m]);r=s['modules'].get(m,{})
 st.caption(plain(r.get('status','pending'))+'｜版本 '+str(r.get('version',0)))
 if r.get('status')=='stale':st.warning('此成果為舊版本，請更新後再使用。')
 data=r.get('content',{})
 if m=='finance' and data:
  f=finance(data['items'],s['brief'].get('budget_twd'))
  c=st.columns(3);c[0].metric('預估總支出',money(f['total_cost_twd']));c[1].metric('預算上限',money(f['budget_twd']));c[2].metric('剩餘預算',money(f['remaining_twd']))
  st.write('預算驗證：'+plain(f['status']))
  table(['項目','數量','單價','小計','估算依據'],[[i.get('name',''),f"{i['quantity']:,}",money(i['unit_cost_twd']),money(i['subtotal_twd']),i.get('assumption','')] for i in f['items']],[24,10,16,16,34],(1,2,3))
  display(data,('items',))
 else:display(data)
 if data:optional_json(data,m)
 draft_panel(m)
 if m not in s.get('drafts',{}):
  ready=all(s['modules'].get(d,{}).get('status')=='completed' for d in dependencies(s,m))
  if not ready:st.info('請先完成：'+'、'.join(MODULES[d] for d in dependencies(s,m) if s['modules'].get(d,{}).get('status')!='completed'))
  if st.button(('更新' if data else '生成')+' '+MODULES[m],key='gen'+m,disabled=not ready,type='primary'):execute(m);st.rerun()
 if m in ('brand_bible','creative_bible') and data:
  f=st.selectbox('核心欄位',list(data),format_func=label,key='lockfield'+m)
  if st.button('鎖定核心設定',key='lock'+m):decide(s,m,f,data[f]);persist();st.rerun()
 st.divider()

def step_for(m):
 return {'brief':1,'strategy':2,'brand_bible':2,'creative_bible':2,'creative':2,'execution':3,'finance':3,'review':4,'final':5}.get(m,0)
def go(index):
 st.session_state.go_step=index;st.rerun()
def step_done(index):
 group=[[],['brief'],[m for m in ('strategy','brand_bible','creative_bible','creative') if m in workflow(s)],[m for m in ('execution','finance') if m in workflow(s)],['review'],['final']][index]
 return bool(s.get('brief_draft') or s['modules'].get('brief')) if index==0 else all(s['modules'].get(m,{}).get('status')=='completed' for m in group)
def condition_value(k,v):
 if v is None or v=='':return '待確認'
 return money(v) if k=='budget_twd' else f'{v:,} 人' if k in ('participants_min','participants_max') else str(v)
def field_text(k,v):
 return st.text_input(FIELDS[k],value=v or '',key='cond_'+k).strip() or None
def condition_panel():
 st.subheader('已知條件')
 st.caption('各階段共用，隨時可以調整。')
 if s['modules'].get('brief',{}).get('status')!='completed':
  st.info('先在 Step 2 確認表單中的人數、預算等資訊；確認後即可在右側隨時修改。')
  return
 values=conditions(s)
 if not s['brief'].get('conditions'):st.caption('舊版條件由原需求文字整理，請核對。')
 if not st.session_state.get('edit_conditions',False):
  for k,v in values.items():
   st.caption(FIELDS[k]);st.write(condition_value(k,v))
  if st.button('調整條件',key='edit_conditions_btn',use_container_width=True):
   st.session_state.edit_conditions=True
   for k in list(st.session_state):
    if k.startswith('cond_'):del st.session_state[k]
   st.rerun()
 else:
  with st.form('conditions_edit'):
   new={}
   for k,v in values.items():
    if k in ('budget_twd','participants_min','participants_max'):
     text=st.text_input(FIELDS[k]+('（NT$）' if k=='budget_twd' else '（人）'),value='' if v is None else f'{v:,}',placeholder='未知可留空',key='cond_'+k)
     new[k]=text
    else:new[k]=field_text(k,v)
   a,b=st.columns(2)
   confirm=a.form_submit_button('確認變更',type='primary')
   cancel=b.form_submit_button('取消')
  if cancel:st.session_state.edit_conditions=False;st.rerun()
  if confirm:
   try:
    for k in ('budget_twd','participants_min','participants_max'):
     if k in new:
      raw=new[k].strip().replace(',','')
      if raw and not raw.isdecimal():raise ValueError(FIELDS[k]+' 請輸入有效整數')
      new[k]=int(raw) if raw else None
    plan=apply_conditions(s,new);persist()
    st.session_state.edit_conditions=False;st.session_state.last_plan=plan;st.rerun()
   except Exception as e:st.error(str(e))
 plan=st.session_state.get('last_plan')
 if plan and plan.get('diff'):
  st.divider()
  st.markdown('**Workflow Controller**')
  st.success('條件已更新，原有成果保留。')
  for k,d in plan['diff'].items():st.caption(FIELDS[k]+'：'+condition_value(k,d['before'])+' → '+condition_value(k,d['after']))
  affected=[m for m in plan['affected'] if m!='final']
  if affected:st.info('需檢查／更新：'+'、'.join(MODULES[m] for m in affected))
  next_m=next_module(s)
  if next_m and next_m!='final' and st.button('前往需要更新的階段',key='impact_go'):go(step_for(next_m))

def settings():
 modes={'manual':'逐模組人工確認','balanced':'混合協作','automatic':'自動提交（仍由你觸發生成）'}
 mode=st.radio('協作方式',list(modes),index=list(modes).index(s.get('mode','balanced')),format_func=modes.get)
 options=[m+':'+k for m in ('strategy','brand_bible','creative_bible','creative','execution','finance') for k,v in SCHEMAS[m].items() if isinstance(v,str)]
 selected=st.multiselect('希望親自確認的欄位',options,default=[o for o in options if s.get('permissions',{}).get(o)],format_func=lambda x:MODULES[x.split(':')[0]]+'｜'+label(x.split(':')[1]))
 if st.button('儲存協作設定'):
  s['mode']=mode
  for o in options:s['permissions'][o]=o in selected
  persist();st.success('已儲存，適用後續生成。')
def decision_ui():
 st.subheader('創意決策')
 options=[m+':'+k for m in workflow(s) if m not in ('brief','review','final') for k,v in SCHEMAS[m].items() if isinstance(v,str)]
 initial='creative:campaign_name'
 topic=st.selectbox('要決定的項目',options,index=options.index(initial) if initial in options else 0,format_func=lambda x:MODULES[x.split(':')[0]]+'｜'+label(x.split(':')[1]))
 m,f=topic.split(':',1)
 st.caption('目前已確認：'+plain(s['decisions'].get(topic,{}).get('selected',{}).get(f)))
 feedback=st.text_area('重新提案意見',key='fb'+topic)
 old=s.get('candidates',{}).get(topic,[])
 if st.button('AI 提供三個方案',key='candidate_call'):
  a=api();n=len(a.logs)
  try:
   with st.spinner('依照回饋提案…'):
    result=a.call(AGENTS[m],'依回饋提出三個不同文字候選方案，不可重複舊名稱',{'brief':s['brief'],'conditions':conditions(s),'field':f,'previous':old,'feedback':feedback},{'candidates':[{'value':'文字提案','reason':'理由'}]})
   values=result['candidates']
   if not isinstance(values,list) or len(values)!=3 or any(not isinstance(x,dict) or not isinstance(x.get('value'),str) or not x['value'].strip() for x in values):raise ValueError('候選方案格式錯誤')
   if len({x['value'].strip() for x in values})!=3 or (old and {x['value'].strip() for x in values}&{x['value'].strip() for x in old}):raise ValueError('模型未提供三個全新的不同方案，已保留舊方案')
   s.setdefault('candidates',{})[topic]=values
  finally:s['logs'].extend(a.logs[n:]);persist()
  st.rerun()
 choices=[c['value'] for c in old]
 selected=st.radio('選擇方案',choices+['自訂方案'],key='choice'+topic)
 for c in old:st.caption(c['value']+'：'+str(c.get('reason','')))
 value=st.text_input('自訂內容',key='custom'+topic).strip() if selected=='自訂方案' else selected
 if value:
  impacted=decision_plan(s,m,f,value)
  st.info('確認欄位：'+MODULES[m]+'｜'+label(f)+'\n\n'+('影響範圍：'+'、'.join(MODULES[x] for x in impacted) if impacted else '不需更新既有成果'))
 if st.button('確認方案',key='dec_confirm',disabled=not bool(value),type='primary'):
  decide(s,m,f,value);persist();st.rerun()
 if st.button('暫緩決策',key='defer'):
  event=decision_snapshot(s,topic)
  s['decisions'][topic]={'module':m,'status':'deferred','selected':{}}
  if m in s['modules']:s['modules'][m]['status']='stale';invalidate(s,m)
  event['after']=copy.deepcopy(s['decisions'][topic]);s.setdefault('decision_events',[]).append(event);persist();st.rerun()
 st.markdown('**決策紀錄**')
 for d in s['decisions'].values():st.write(MODULES.get(d['module'],d['module'])+'｜'+plain(d['status'])+'｜'+plain(d['selected']))
 if s.get('decision_events') and st.button('撤銷最近一次決策',key='undo'):
  undo_latest(s);persist();st.rerun()
 if not s.get('decision_events') and s['decisions']:st.caption('舊版決策沒有可安全回復的狀態紀錄。')

# Left navigation and project state.
if 'pending_module' in st.session_state:
 i,m=st.session_state.pop('pending_module');st.session_state['module_group_'+str(i)]=m
if 'go_step' in st.session_state:st.session_state.step_navigation=st.session_state.pop('go_step')
if 'step_navigation' not in st.session_state:
 m=next_module(s)
 st.session_state.step_navigation=step_for(m) if s['modules'].get('brief') and m else (1 if s.get('brief_draft') else 0)
st.sidebar.markdown('**'+(s['brief'].get('project_name') or '未命名企劃')+'**')
st.sidebar.progress(sum(step_done(i) for i in range(6))/6)
st.sidebar.caption(f'已完成 {sum(step_done(i) for i in range(6))} / 6 步驟')
step=st.sidebar.radio('企劃流程',list(range(6)),key='step_navigation',format_func=lambda i:('✓ ' if step_done(i) else '')+f'Step {i+1}｜'+STEPS[i])
with st.sidebar.expander('專案備份與還原'):
 st.download_button('下載 Checkpoint',json.dumps(s,ensure_ascii=False,indent=2),'checkpoint.json')
 upload=st.file_uploader('匯入 Checkpoint',type='json')
 if upload and st.button('還原專案'):
  try:
   obj=json.load(upload);st.session_state.state=restore(obj.get('project_state',obj))
   for k in ('last_plan','edit_conditions','module_group_2','module_group_3','brief_editor_key'):st.session_state.pop(k,None)
   nxt=next_module(st.session_state.state);go(step_for(nxt) if nxt else (5 if st.session_state.state['modules'].get('brief') else 0))
  except Exception as e:st.error(str(e))
 if st.button('建立新專案'):
  st.session_state.state=new_state('')
  for k in ('last_plan','edit_conditions','brief_editor_key','module_group_2','module_group_3'):st.session_state.pop(k,None)
  go(0)
with st.sidebar.expander('人機協作設定'):settings()

# Center work area plus persistent right-side condition panel.
main,right=st.columns([2.5,1],gap='large')
with right:
 with st.container(border=True):condition_panel()

with main:
 st.caption(f'STEP {step+1} OF 6')
 st.title(STEPS[step])
 try:
  if step==0:
   st.caption('從一個想法開始，先描述你想完成什麼。')
   request=st.text_area('你的企劃想法',s['request'],height=130,key='req_'+s['id'])
   if st.button('儲存需求並開始',type='primary'):
    if not request.strip():raise ValueError('請先輸入需求')
    if request.strip()!=s['request'] and s['modules'].get('brief'):raise ValueError('已有確認過的企劃，請在右側調整條件，或新增專案。')
    s['request']=request.strip();persist();st.success('需求已儲存。')
   if s['request']:
    answer=st.text_area('補充需求或回答 AI 問題（選填）',key='answer_'+s['id'])
    if st.button('AI 整理需求及提出問題'):
     if answer.strip():s['interview'].append(answer.strip());persist()
     s['brief_draft']=call('brief');persist();st.rerun()
    if 'brief_draft' in s:
     with st.container(border=True):display(s['brief_draft'],('conditions',));optional_json(s['brief_draft'],'brief')
     st.success('需求分析完成，可以前往下一步確認 Brief。')
     if st.button('前往 Step 2｜確認條件 →',type='primary'):go(1)
  elif step==1:
   st.caption('確認 AI 整理的需求，未知事項可以先保留。')
   d=s.get('brief_draft',s['brief'])
   if not d:st.info('請先完成需求訪談。')
   else:
    with st.form('brief_form'):
     data=dict(d);data['project_name']=st.text_input('企劃名稱',d.get('project_name',''))
     types=['activity','brand','cross_media'];data['project_types']=st.multiselect('企劃類型',types,default=[x for x in d.get('project_types',[]) if x in types],format_func=plain)
     data['target_audience']=st.text_area('目標受眾',d.get('target_audience',''))
     raw=st.text_input('預算上限（NT$，未知留空）',value='' if d.get('budget_twd') is None else f"{d['budget_twd']:,}")
     for k in ('objectives','requirements','constraints','unanswered_questions'):
      data[k]=[x.strip() for x in st.text_area(label(k),'\n'.join(map(str,d.get(k,[])))).splitlines() if x.strip()]
     st.markdown('**可編輯的已知條件**')
     preview_state={**s,'brief':data};base=conditions(preview_state)
     fields=[k for k in visible_fields(preview_state) if k not in ('budget_twd','target_audience')]
     condition_input={}
     for k in fields:
      v=base.get(k)
      condition_input[k]=st.text_input(FIELDS[k],value='' if v is None else str(v),placeholder='未知可留空',key='brief_condition_'+s['id']+'_'+k)
     if st.form_submit_button('確認 Brief',type='primary'):
      cleaned=raw.replace(',','').strip()
      if cleaned and not cleaned.isdecimal():raise ValueError('請輸入合法整數預算')
      data['budget_twd']=int(cleaned) if cleaned else None
      validate_brief(data)
      raw_conditions={}
      for k,v in condition_input.items():
       v=v.strip()
       if k in ('participants_min','participants_max'):
        if v and not v.isdecimal():raise ValueError(FIELDS[k]+' 請輸入正整數')
        raw_conditions[k]=int(v) if v else None
       else:raw_conditions[k]=v or None
      validate_conditions(raw_conditions)
      data['conditions']=raw_conditions
      if data!=s['brief'] or s['modules'].get('brief',{}).get('status')!='completed':commit(s,'brief',data,AGENTS['brief'])
      s['brief_draft']=data;persist();st.rerun()
   if step_done(1):st.success('條件已確認。右側可以隨時調整。')
  elif step in (2,3):
   st.caption('每個模組完成後，系統會提示下一個模組。')
   group=[m for m in (('strategy','brand_bible','creative_bible','creative') if step==2 else ('execution','finance')) if m in workflow(s)]
   preferred=next((m for m in group if s['modules'].get(m,{}).get('status')!='completed'),group[-1])
   current=st.selectbox('目前模組',group,index=group.index(preferred),key='module_group_'+str(step),format_func=lambda m:MODULES[m]+'｜'+plain(s['modules'].get(m,{}).get('status','pending')))
   module_panel(current)
   if s['modules'].get(current,{}).get('status')=='completed':
    idx=group.index(current)
    if idx<len(group)-1:
     nxt=group[idx+1]
     st.success('本模組已完成。接下來：'+MODULES[nxt])
     if st.button('前往 '+MODULES[nxt],key='module_next'+str(step)):
      st.session_state.pending_module=(step,nxt);st.rerun()
   if step==2:
    with st.expander('名稱、標語與其他創意決策',expanded=False):decision_ui()
  elif step==4:
   q=quality(s);st.subheader(plain(q['status']));st.caption('局部修正次數：'+str(s['revision_count'])+' / 2')
   if q['issues']:table(['嚴重程度','問題分類','問題','建議','來源'],[[i.get('severity',''),i.get('category',MODULES.get(i['module'],i['module'])),i.get('description',''),i.get('recommendation','—'),plain(i.get('source'))] for i in q['issues']],[16,17,31,28,8],severity=(0,4))
   ready=all(s['modules'].get(d,{}).get('status')=='completed' for d in dependencies(s,'review'))
   if not ready:st.info('請先更新標記為待更新的模組，再進行品質審查。')
   if st.button('AI 品質審查',type='primary',disabled=not ready):execute('review');st.rerun()
   if s['modules'].get('review',{}).get('status')=='completed':
    target=st.selectbox('選擇需要修正的模組',[m for m in workflow(s) if m not in ('brief','review','final')],format_func=MODULES.get)
    extra=st.text_area('額外修正指示（選填）')
    if st.button('執行局部修正',disabled=s['revision_count']>=2):
     issues=revision_issues(s,target)
     if not issues and not extra.strip():raise ValueError('沒有此模組的重大問題，請補充修正指示')
     execute(target,json.dumps(issues,ensure_ascii=False)+'\n'+extra,True);go(step_for(target))
   if q['status']=='READY_FOR_CONFIRMATION' and st.button('人工確認正式結案'):execute('final');st.rerun()
  else:
   st.caption('可隨時下載目前企劃；未完成的模組會保留狀態。')
   if s['modules'].get('final',{}).get('status')!='completed':st.warning('目前為企劃草案，未正式結案。')
   else:st.success('企劃已正式結案。')
   cols=st.columns(3);cols[0].download_button('Markdown',markdown(s),'proposal.md');cols[1].download_button('HTML',html_export(s),'proposal.html',mime='text/html');cols[2].download_button('JSON',json.dumps(s,ensure_ascii=False,indent=2),'proposal.json')
   st.markdown(markdown(s))
  # Single guided next action, distinct from optional manual navigation.
  if step>0:
   with st.container(border=True):
    if step<5:
     m=next_module(s)
     if step_done(step):
      st.markdown('**接下來：Step '+str(step+2)+'｜'+STEPS[step+1]+'**')
      if st.button('進入下一步 →',key='nextstep',type='primary'):go(step+1)
     elif m and step_for(m)!=step:
      st.markdown('**目前需要先完成：'+MODULES[m]+'**')
      if st.button('前往待處理階段',key='gomissing'):go(step_for(m))
     elif m:st.info('請先完成本階段的 '+MODULES[m]+'，即可進入下一步。')
     elif s.get('drafts'):st.info('請先確認待提交的模組草稿。')
    if step==4 and not step_done(4):
     if st.button('先查看目前企劃草案',key='draft_output'):go(5)
    if st.button('← 上一步',key='prevstep'):go(step-1)
 except Exception as e:st.error(str(e))
