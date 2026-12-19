"""Render the existing project state as readable HTML and Markdown; no API calls."""
import html,re
from agency_core import quality, finance, workflow

MODULES = {
 'brief':'專案需求與目標','strategy':'策略規劃','brand_bible':'品牌規範',
 'creative_bible':'創意規範','creative':'創意提案與跨媒介應用',
 'execution':'執行規劃','finance':'財務預算','review':'品質審查','final':'結案'
}
LABELS = {
 'conditions':'已確認的共享條件（優先於歷史文字）','participants_min':'最少人數','participants_max':'最多人數','location':'地點','duration':'活動時間','event_date':'預計日期','brand_positioning':'品牌定位','price_range':'價格區間','other_constraints':'其他已知限制','project_name':'企劃名稱','project_types':'企劃類型','target_audience':'目標受眾',
 'objectives':'企劃目標','budget_twd':'預算上限（NT$）','requirements':'需求',
 'constraints':'限制條件','unanswered_questions':'待確認事項',
 'positioning':'定位','audience_analysis':'受眾分析','value_proposition':'價值主張',
 'strategies':'策略','success_indicators':'成效指標','values':'核心價值',
 'personality':'品牌個性','tone_of_voice':'語言風格','visual_identity':'視覺識別',
 'restrictions':'限制','concept':'核心概念','narrative':'創意敘事','mood':'氛圍',
 'color_palette':'色彩規範','visual_style':'視覺風格','creative_rules':'創意規則',
 'forbidden_elements':'禁用元素','campaign_name':'活動名稱','slogan':'標語',
 'proposals':'企劃提案','media_applications':'媒介應用','image_prompt':'圖片生成提示詞',
 'timeline':'時程','tasks':'工作事項','resources':'資源與成本估算','staffing':'人力分工',
 'contingency_plans':'應變方案','items':'成本明細','assumptions':'估算依據',
 'financial_risks':'財務風險','summary':'審查摘要','strengths':'優點','issues':'問題清單',
 'completion_status':'結案狀態','module':'模組','category':'問題分類','severity':'嚴重程度',
 'description':'問題','recommendation':'建議','source':'來源',
 'status':'狀態','selected':'已選設定','name':'項目','quantity':'數量',
 'unit_cost_twd':'單價','subtotal_twd':'小計','assumption':'估算依據',
 'schedule':'活動流程','event_schedule':'活動流程','event_flow':'活動流程','time':'時間','activity':'活動內容','financial_budget':'財務估算（AI 提案，尚未經 Python 驗證）',
 'total_budget_twd':'總預算','estimated_cost_twd':'預估費用','subtotal_estimated_twd':'預估小計',
 'total_cost_twd':'總支出','remaining_twd':'剩餘預算','item':'項目','cost_breakdown':'成本明細',
 'estimated_cost':'預估費用','cost_twd':'費用','amount_twd':'金額','total_estimated_twd':'預估總額',
 'estimated_total_twd':'預估總額','total_estimated_cost_twd':'預估總費用','subtotal_cost_twd':'小計',
 'budget_breakdown':'預算明細','budget_items':'預算項目','payment_fee_twd':'付款手續費',
 'contingency_twd':'備用金','contingency_budget_twd':'備用金預算','contingency':'應變措施',
 'fee_per_person_twd':'每人費用','registration_fee_twd':'報名費','revenue_twd':'收入',
 'deadline':'期限','date':'日期','start_time':'開始時間','end_time':'結束時間','task':'工作事項',
 'owner':'負責人','role':'角色','person':'人員','responsibility':'職責','details':'詳細內容',
 'notes':'備註','note':'備註','phase':'階段','stage':'階段','milestone':'里程碑',
 'deliverable':'成果','deliverables':'成果清單','channel':'媒介','format':'格式','purpose':'用途',
 'color':'顏色','hex':'色碼','usage':'使用方式','risk':'風險','mitigation':'因應措施',
 'action':'行動','priority':'優先程度','count':'數量','estimated_quantity':'預估數量',
 'unit':'單位','unit_price_twd':'單價','estimated_unit_cost_twd':'預估單價',
 'budget_remaining_twd':'剩餘預算','remaining_budget_twd':'剩餘預算',
 'costs':'成本明細','budget':'預算','total':'合計','subtotal':'小計','cost':'成本',
 'estimated_subtotal_twd':'預估小計','total_estimated_cost':'預估總費用','actual_cost_twd':'實際成本'

}
VALUES={'activity':'活動企劃','brand':'品牌企劃','cross_media':'跨媒介創意',
 'completed':'已生成','stale':'待更新','pending':'未完成','approved':'已確認',
 'deferred':'暫緩','NEEDS_REVISION':'需要修正','REVIEW_REQUIRED':'待審查',
 'READY_FOR_CONFIRMATION':'待最終確認','WITHIN_BUDGET':'估算未超支',
 'OVER_BUDGET':'估算超支','BUDGET_UNKNOWN':'預算未確認',
 'Critical':'Critical','Major':'Major',
 'Minor':'Minor','Suggestion':'Suggestion','rule':'系統規則','AI':'AI'}
def label(key):
 key=str(key);normalized=re.sub(r'[^a-z0-9]+','_',key.lower()).strip('_')
 if key in LABELS:return LABELS[key]
 if normalized in LABELS:return LABELS[normalized]
 if normalized.endswith('_twd'):return '新台幣金額（原欄位：'+key+'）'
 return key if re.search(r'[\u3400-\u9fff]',key) else '其他欄位（'+key+'）'
def is_money_key(key):
 return bool(re.search(r'(?:^|[_\s])twd$',str(key),flags=re.I))
def format_field(key,value):
 if is_money_key(key):
  if value is None:return '待確認'
  if type(value) in (int,float):return f'NT${value:,.2f}'.rstrip('0').rstrip('.') if type(value)==float else money(value)
  if isinstance(value,str):
   raw=value.strip().replace(',','')
   if re.fullmatch(r'-?\d+(?:\.\d+)?',raw):
    return f'NT${int(raw):,}' if '.' not in raw else f'NT${float(raw):,.2f}'.rstrip('0').rstrip('.')
 return plain(value)
def records_table(value):
 if not isinstance(value,list) or not value or not all(isinstance(row,dict) for row in value):return None
 keys=list(dict.fromkeys(k for row in value for k in row))
 if not keys:return None
 return [label(k) for k in keys],[[format_field(k,row.get(k)) for k in keys] for row in value],[i for i,k in enumerate(keys) if is_money_key(k) or k in ('quantity','count')]

def format_twd(text):
 def amount(v):return f"{int(v.replace(',', '')):,}"
 text=re.sub(r"(?:新台幣|新臺幣|NT\$|TWD)\s*([0-9][0-9,]*)(?![0-9,.])",lambda m:"NT$"+amount(m[1]),text,flags=re.I)
 text=re.sub(r"(?<![0-9,$])([0-9][0-9,]*)\s*[-–‑～~至]\s*([0-9][0-9,]*)\s*(?:元|TWD)(?![a-zA-Z])",lambda m:"NT$"+amount(m[1])+"–"+amount(m[2]),text,flags=re.I)
 text=re.sub(r"(?<![0-9,$.])([0-9][0-9,]*)\s*(?:元|TWD)(?![a-zA-Z])",lambda m:"NT$"+amount(m[1]),text,flags=re.I)
 return text
def plain(value):
 if value is None:return '待確認'
 if isinstance(value,bool):return '是' if value else '否'
 if isinstance(value,str):return format_twd(VALUES.get(value,MODULES.get(value,value)))
 if isinstance(value,list):return '；'.join(plain(v) for v in value) or '無'
 if isinstance(value,dict):return '；'.join(label(k)+'：'+format_field(k,v) for k,v in value.items()) or '無'
 return str(value)
def money(value):return '待確認' if value is None else f'NT${value:,}'
def make_blocks(s):
 q=quality(s); blocks=[]
 def section(title):blocks.append(('heading',title))
 def field(k,v):
  blocks.append(('subheading',label(k)))
  records=records_table(v)
  if records:blocks.append(('table',(records[0],records[1])))
  elif isinstance(v,list):blocks.append(('list',[plain(x) for x in v] or ['無']))
  elif isinstance(v,dict):
   if not v:blocks.append(('paragraph','無'))
   for a,b in v.items():
    if isinstance(b,(list,dict)):field(a,b)
    else:blocks.append(('paragraph',label(a)+'：'+format_field(a,b)))
  else:blocks.append(('paragraph',format_field(k,v)))
 blocks.append(('status',plain(q['status'])+'（'+q['status']+'）'))
 blocks.append(('notice','估價、授權、場地與待確認事項不代表已取得正式確認。最新共享條件優先於歷史需求敘述；標記待更新的模組仍是舊版草案。'))
 for m in workflow(s):
  if m in ('review','final'):continue
  section(MODULES.get(m,m))
  r=s['modules'].get(m,{})
  blocks.append(('paragraph','模組狀態：'+plain(r.get('status','pending'))))
  data=r.get('content',{})
  if not data:continue
  if m=='brief':
   from controller import conditions
   field('conditions',conditions(s))
  for k,v in data.items():
   if m=='brief' and k=='conditions':continue
   if m=='finance' and k=='items':
    try:
     f=finance(v,s['brief'].get('budget_twd'))
     blocks.append(('subheading','成本明細（NT$）'))
     blocks.append(('table',(['項目','數量','單價','小計','估算依據'],[[plain(i.get('name','未命名')),plain(i['quantity']),money(i['unit_cost_twd']),money(i['subtotal_twd']),plain(i.get('assumption'))] for i in f['items']])))
     blocks.append(('metrics',[('預估總支出',money(f['total_cost_twd'])),('預算上限',money(f['budget_twd']) if f['budget_twd'] is not None else '待確認'),('剩餘預算',money(f['remaining_twd']) if f['remaining_twd'] is not None else '待確認')]))
     blocks.append(('paragraph','預算驗證：'+plain(f['status'])+'（'+f['status']+'）。待確認或暫列零元的費用尚可能增加總支出。'))
    except (ValueError,TypeError,KeyError):field(k,v);blocks.append(('notice','財務資料格式待修正，暫無有效預算驗證。'))
   else:field(k,v)
 section('品質審查與待修正事項')
 review=s['modules'].get('review',{})
 blocks.append(('paragraph','審查模組狀態：'+plain(review.get('status','pending'))))
 for k,v in review.get('content',{}).items():
  if k!='issues':field(k,v)
 if q['issues']:
  blocks.append(('table',(['嚴重程度','模組／問題分類','問題','建議','來源'],[[plain(i.get('severity')),plain(i.get('category',i.get('module'))),plain(i.get('description')),plain(i.get('recommendation')),plain(i.get('source'))] for i in q['issues']])))
 else:blocks.append(('paragraph','目前沒有列出的品質問題；請依審查狀態判斷是否完成審查。'))
 if s.get('decisions'):
  section('使用者決策紀錄')
  for k,v in s['decisions'].items():
   blocks.append(('paragraph',plain(v.get('module',k))+'｜'+plain(v.get('status'))))
   field('selected',v.get('selected',{}))
 return blocks
def mdcell(s):return str(s).replace('|',r'\|').replace('\n',' ')
def markdown(s):
 lines=['# '+plain(s.get('brief',{}).get('project_name','AI Creative Agency'))]
 for kind,value in make_blocks(s):
  if kind=='heading':lines.append('## '+value)
  elif kind=='subheading':lines.append('### '+value)
  elif kind=='status':lines.append('**企劃狀態：'+value+'**')
  elif kind=='notice':lines.append('> '+value)
  elif kind=='paragraph':lines.append(value)
  elif kind=='list':lines.append('\n'.join('- '+v for v in value))
  elif kind=='metrics':lines.append('\n'.join('- **'+k+'：** '+v for k,v in value))
  elif kind=='table':
   heads,rows=value
   lines.append('\n'.join(['| '+' | '.join(map(mdcell,heads))+' |','| '+' | '.join('---' for _ in heads)+' |']+['| '+' | '.join(map(mdcell,row))+' |' for row in rows]))
 return '\n\n'.join(lines)
def html_export(s):
 e=html.escape
 name=plain(s.get('brief',{}).get('project_name','AI Creative Agency'))
 parts=[]
 for kind,value in make_blocks(s):
  if kind=='heading':parts.append('<h2>'+e(value)+'</h2>')
  elif kind=='subheading':parts.append('<h3>'+e(value)+'</h3>')
  elif kind=='status':parts.append('<p class="status">企劃狀態：'+e(value)+'</p>')
  elif kind=='notice':parts.append('<p class="notice">'+e(value)+'</p>')
  elif kind=='paragraph':parts.append('<p>'+e(value)+'</p>')
  elif kind=='list':parts.append('<ul>'+''.join('<li>'+e(v)+'</li>' for v in value)+'</ul>')
  elif kind=='metrics':parts.append('<div class="metrics">'+''.join('<div><span>'+e(k)+'</span><strong>'+e(v)+'</strong></div>' for k,v in value)+'</div>')
  elif kind=='table':
   heads,rows=value
   widths=[16,17,31,28,8] if heads[0]=='嚴重程度' else [24,10,16,16,34] if heads==['項目','數量','單價','小計','估算依據'] else [100/len(heads)]*len(heads)
   cols='<colgroup>'+''.join('<col style="width:'+str(w)+'%">' for w in widths)+'</colgroup>'
   cls='review-table' if heads[0]=='嚴重程度' else 'finance-table' if heads==['項目','數量','單價','小計','估算依據'] else 'generic-table'
   parts.append('<div class="table-wrap"><table class="'+cls+'">'+cols+'<thead><tr>'+''.join('<th>'+e(h)+'</th>' for h in heads)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+e(c)+'</td>' for c in row)+'</tr>' for row in rows)+'</tbody></table></div>')
 css="""*{box-sizing:border-box}body{margin:0;background:#F4F7FA;color:#1b2438;font:16px/1.75 system-ui,'Microsoft JhengHei',sans-serif}main{max-width:1050px;margin:34px auto;background:white;padding:44px 54px;border:1px solid #dbe5ed;border-radius:14px}header{padding-bottom:22px;border-bottom:2px solid #547894}header small{color:#547894;font-weight:700;letter-spacing:.08em}h1{font-size:34px;line-height:1.3;margin:8px 0}h2{font-size:24px;margin:36px 0 16px;padding-bottom:9px;border-bottom:1px solid #dce1ee;color:#34536b}h3{font-size:18px;margin:20px 0 6px;color:#29334c}p{margin:6px 0 12px;white-space:pre-line}ul{padding-left:1.45em;margin:6px 0 14px}li{margin:4px 0;overflow-wrap:anywhere}.status{display:inline-block;margin-top:22px;padding:6px 13px;background:#e7eef5;color:#34536b;border-radius:7px;font-weight:700}.notice{border-left:4px solid #e1a850;background:#fff8e9;padding:12px 16px}.table-wrap{overflow-x:auto;margin:14px 0 22px}table{border-collapse:collapse;width:100%;min-width:790px;font-size:14px;table-layout:fixed}th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #e5e8f0;vertical-align:top;overflow-wrap:anywhere}th{background:#e7eef5;color:#34536b;white-space:nowrap}.review-table th:first-child,.review-table td:first-child,.review-table td:last-child{white-space:nowrap}.finance-table td:nth-child(2),.finance-table td:nth-child(3),.finance-table td:nth-child(4){text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}tbody tr:nth-child(even){background:#fafbfe}.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:16px 0}.metrics div{background:#edf3f8;border-radius:8px;padding:14px}.metrics span{display:block;font-size:13px;color:#5c7382}.metrics strong{font-size:22px;display:block;color:#34536b}footer{margin-top:40px;padding-top:15px;border-top:1px solid #dce1ee;color:#60687a;font-size:13px}@media(max-width:700px){main{margin:0;padding:22px;border-radius:0}h1{font-size:26px}.metrics{grid-template-columns:1fr}}@media print{body{background:white}main{margin:0;padding:0;border:0}h2,h3{break-after:avoid}tr{break-inside:avoid}.table-wrap{overflow:visible}}"""
 return '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(name)+'</title><style>'+css+'</style></head><body><main><header><small>AI Creative Agency｜企劃報告</small><h1>'+e(name)+'</h1></header>'+''.join(parts)+'<footer>由 AI Creative Agency 根據共享專案資料輸出。請確認待修正事項與估算依據。</footer></main></body></html>'
