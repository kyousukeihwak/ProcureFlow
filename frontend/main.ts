import {createApp,ref,reactive,computed,nextTick} from 'vue/dist/vue.esm-bundler.js'
import './style.css'
const names:Record<string,string>={'3-way match, invoice before GR':'三方 · 允许先收票','3-way match, invoice after GR':'三方 · 基于收货验票',Consignment:'寄售采购','2-way match':'两方匹配'}
const labels:Record<string,string>={
  "Block Purchase Order Item": "冻结采购行",
  "Cancel Goods Receipt": "冲销收货",
  "Cancel Invoice Receipt": "冲销收票",
  "Cancel Subsequent Invoice": "取消后续发票",
  "Change Approval for Purchase Order": "变更采购订单审批",
  "Change Currency": "变更币种",
  "Change Delivery Indicator": "变更交货标识",
  "Change Final Invoice Indicator": "变更最终发票标识",
  "Change Price": "变更采购价格",
  "Change Quantity": "变更采购数量",
  "Change Rejection Indicator": "变更拒绝标识",
  "Change Storage Location": "变更库存地点",
  "Change payment term": "变更付款条件",
  "Clear Invoice": "清账",
  "Create Purchase Order Item": "建立采购行",
  "Create Purchase Requisition Item": "建立请购行",
  "Delete Purchase Order Item": "删除采购行",
  "Reactivate Purchase Order Item": "重新启用采购行",
  "Receive Order Confirmation": "接收订单确认",
  "Record Goods Receipt": "登记收货",
  "Record Invoice Receipt": "登记发票",
  "Record Service Entry Sheet": "服务录入",
  "Record Subsequent Invoice": "登记后续发票",
  "Release Purchase Order": "批准采购订单",
  "Release Purchase Requisition": "批准采购申请",
  "Remove Payment Block": "解除付款冻结",
  "SRM: Awaiting Approval": "SRM 等待审批",
  "SRM: Change was Transmitted": "SRM 已传送变更",
  "SRM: Complete": "SRM 完成",
  "SRM: Created": "SRM 创建",
  "SRM: Deleted": "SRM 删除",
  "SRM: Document Completed": "SRM 单据完成",
  "SRM: Held": "SRM 暂存",
  "SRM: In Transfer to Execution Syst.": "SRM 正在传送至执行系统",
  "SRM: Incomplete": "SRM 未完成",
  "SRM: Ordered": "SRM 已下单",
  "SRM: Transaction Completed": "SRM 事务完成",
  "SRM: Transfer Failed (E.Sys.)": "SRM 传送失败",
  "Set Payment Block": "设置付款冻结",
  "Update Order Confirmation": "更新订单确认",
  "Vendor creates debit memo": "供应商开具借项通知单",
  "Vendor creates invoice": "供应商开票"
}
createApp({setup(){
 const tabs=['采购行查询','清账待查','流程关系','采购周期','采购凭证','供应商分析','管理驾驶舱','数据质量','规则核查']
 const initial={tab:tabs[0],category:'',term:'',page:1,mode:'seq',policy:'raw',scope:'all',definition:'raw',early:'all',status:'全部',doc:'',case:'',node:'',company:'',vendor:'',order:'lines',back:1,origin:'',kind:'year',seq:'',related:''}
 const state=reactive({...initial})
 const summary=ref(),version=ref(''),error=ref(''),busy=ref(false),result=ref(),cycles=ref(),variants=ref(),events=ref([]),dialog=ref<HTMLDialogElement>()
 let serial=0,traceSerial=0
 function save(){
  const params=new URLSearchParams()
  for(const [k,v] of Object.entries(state))if(v!=='')params.set(k,String(v))
  history.replaceState(null,'','?'+params)
 }
 async function api(path:string,params:Record<string,string>={}){
  const signal=AbortSignal.timeout(9000)
  let r
  try{r=await fetch('/api/v1/'+path+'?'+new URLSearchParams(params),{signal})}
  catch{throw Error(signal.aborted?'请求超时，请重试':'连接失败，请检查本机服务')}
  if(!r.ok)throw Error(r.status===503?'快照已变更，请重启服务后刷新':r.status===404?'找不到该记录':r.status===422?'请检查筛选条件':'服务暂时不可用，请重试')
  const b=await r.json()
  if(version.value && version.value!==b.meta.dataset_version)throw Error('数据版本变化，请刷新')
  version.value=b.meta.dataset_version
  return b
 }
 const supplier=computed(()=>state.tab===tabs[5])
 const companies=ref<string[]>([])
 const share=(x:number,n:number)=>n?(100*x/n).toFixed(1)+'%':'—'
 const days=(h:number|null)=>h==null?'—':(h/24).toFixed(1)
 function drill(v:string){state.origin=state.tab;state.back=state.page;state.vendor=v;state.tab=tabs[0];state.term='';load()}
 function goBack(){if(state.origin===tabs[6]){change(tabs[6]);return}state.tab=tabs[5];state.vendor='';state.term='';load(Number(state.back))}
 const graph=computed(()=>state.tab===tabs[2]),docs=computed(()=>state.tab===tabs[4])
 const rows=computed(()=>result.value?.data||[])
 const rules='PF-CLEAR-1.0'
 const statuses=['待复核','需补证','已解释','转交核查']
 const saved=ref<Record<string,any>>({}),note=ref(''),decision=ref('待复核'),feedback=ref('')
 const denominator=ref(0)
 const ruleId=()=>riskTab.value&&state.kind!=='early'?rows.value.version+':'+state.kind:rules
 const key=(id:string)=>[ruleId(),version.value,id].join(':')
 const record=(id:string)=>saved.value[id]||{status:statuses[0],note:''}
 const work=computed(()=>state.tab===tabs[1])
 const current=computed(()=>riskTab.value?rows.value.rows?.find((r:any)=>r.case_id===state.case&&String(r.seq)===state.seq&&String(r.related_seq)===state.related):work.value&&Array.isArray(rows.value)?rows.value.find((r:any)=>r.case_id===state.case):null)
 const dirty=computed(()=>!!current.value&&(note.value!==record(state.case).note||decision.value!==record(state.case).status))
 const recorded=computed(()=>rows.value.filter((r:any)=>record(r.case_id).updated).length)
 function requestClose(){
  if(!dirty.value||window.confirm('复核修改尚未保存，确定放弃本次修改并关闭吗？'))dialog.value?.close()
 }
 window.addEventListener('beforeunload',e=>{
  if(dirty.value){e.preventDefault();e.returnValue=true}
 })
 const early=computed(()=>rows.value.filter((r:any)=>(state.early==='all'||r[state.early])&&(state.status==='全部'||record(r.case_id).status===state.status)))
 const documents=computed(()=>new Set(rows.value.map((r:any)=>r.case_id.split('_')[0])).size)
 const pending=computed(()=>rows.value.filter((r:any)=>record(r.case_id).status==='待复核').length)
 function readReviews(items:any[]){
  const local:Record<string,any>={}
  for(const r of items){
   try{const x=JSON.parse(localStorage.getItem(key(r.case_id))||'null')
    if(x&&statuses.includes(x.status))local[r.case_id]=x
   }catch{error.value='无法读取本机复核记录，请检查浏览器存储权限'}
  }
  saved.value=local
 }
 function commit(){
  if(!current.value)return
  if(!note.value.trim()){feedback.value='请填写复核依据';return}
  const x={status:decision.value,note:note.value.trim(),updated:new Date().toISOString()}
  try{localStorage.setItem(key(state.case),JSON.stringify(x));saved.value[state.case]=x;note.value=x.note;feedback.value='已保存到当前浏览器'}catch{feedback.value='保存失败，请检查浏览器存储权限'}
 }
 function gap(r:any){
  const minutes=(Math.max(Date.parse(r.ir),Date.parse(r.gr))-Date.parse(r.clear))/60000
  return Math.floor(minutes/1440)+' 天 '+Math.floor(minutes%1440/60)+' 小时 '+Math.floor(minutes%60)+' 分'
 }
 const proof=(e:any)=>['Record Invoice Receipt','Record Goods Receipt','Clear Invoice','Set Payment Block','Remove Payment Block'].includes(e.activity)
 function download(detail:boolean){
  const entries=detail?[current.value]:early.value
  const content={rules:ruleId(),dataset_version:version.value,generated_utc:new Date().toISOString(),scope:riskTab.value?signals[state.kind].join(' · '):'简单三方周期，清账早于收货或登记，仅供复核',records:entries.map((r:any)=>({...r,review:record(r.case_id),events:detail?events.value:undefined}))}
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(content,null,2)],{type:'application/json'}))
  a.download='ProcureFlow-'+(detail?state.case:'reviews')+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 }
 const focus=computed(()=>graph.value&&result.value?(rows.value.nodes.find((x:any)=>x.activity===state.node)||rows.value.nodes[0]):null)
 const stack:string[]=[]
 function explore(a:string){if(a)stack.push(focus.value.activity);state.node=a||stack.pop()||'';save()}
 function near(left:boolean){
  return rows.value.edges.filter((e:any)=>e.a!==e.b&&(left?e.b:e.a)===focus.value.activity).slice(0,5)
 }
 const strict=computed(()=>state.mode==='strict')
 const unit=computed(()=>strict.value?'可能连接数':'转移次数')
 const count=(e:any)=>e.possible_pair_count??e.transition_count
 const cat=computed(()=>state.category)
 const num=(v:number)=>v.toLocaleString('zh-CN')
 const date=(t:string)=>t?.slice(0,19).replace('T',' ')
 const pct=(v:number)=>(100*v/summary.value.categories[state.category]).toFixed(2)+'%'
 const picker=ref(0)
 const riskTab=computed(()=>state.tab===tabs[8])
 const signals:any={
 early:['清账顺序','简单三方样本中清账早于收货或发票登记。关联到两者中较晚的节点。请核实补录日期、解冻依据和清账凭证。'],
 price:['多次改价','调价可能来自合同修订。核对价格变更依据、批准记录及生效日期。日志不能证明涨价或损失。'],
 quantity:['多次改量','需求调整或分批交付可能引起改量。对照请购、变更记录及交付计划。'],
 cancel_gr:['多次收货冲销','退货或过账更正可能产生多次冲销。请核对收货凭证和冲销引用，勿推算净数量。'],
 cancel_ir:['多次收票冲销','更正发票可能产生冲销。核对原发票、取消原因和后续登记，不代表重复付款。']}
 const qualityChecks:any={year:['窗口外年份','2017–2019 年之外的事件，仅提示检查原始业务日期。'],exact:['字段完全相同','同一行内活动、时间、金额原文、资源、用户相同，列出首条之后的记录。'],tie:['相邻同刻','同一行内相邻事件时间相同。顺序仅来自日志，不能推断因果。'],midnight:['UTC 午夜','时间为 00:00:00 UTC，可能与日期精度或批处理有关。']}
 const checks=computed(()=>riskTab.value?signals:qualityChecks)
 function evidence(r:any){state.seq=String(r.seq);state.related=String(r.related_seq||'');trace(r.case_id)}
 const board=ref()
 function openPanel(index:number,category='',early='all'){
  Object.assign(state,initial,{tab:tabs[index],category,early})
  load()
 }
 async function dashboard(){
  const categories=Object.keys(summary.value.categories).filter(k=>k.startsWith('3-way'))
  const [all,alerts,...groups]=await Promise.all([api('suppliers',{page_size:'5'}),api('early'),...categories.map(category=>api('suppliers',{category,page_size:'1'}))])
  const total=all.data.totals
  const series=groups.map((r,j)=>({...r.data.totals,category:categories[j]}))
  if(total.lines!==summary.value.items||alerts.data.length!==total.early||series.reduce((n,x)=>n+x.simple,0)!==total.simple)throw Error('汇总口径不一致，请核对快照')
  return {total,series,max:Math.ceil(Math.max(...series.map(x=>x.p90_hours))/480)*480,vendors:all.data.vendors,docs:new Set(alerts.data.map(x=>x.case_id.split('_')[0])).size,
   alerts:[{title:'早于发票登记',key:'clear_before_ir'},{title:'早于收货登记',key:'clear_before_gr'}].map(x=>({...x,count:alerts.data.filter(r=>r[x.key]).length})),
   cards:[{title:'采购凭证',tab:4,value:total.documents,desc:num(total.lines)+' 个采购行'},
    {title:'原始业务事件',tab:2,value:summary.value.events,desc:'选择类别查看流程'},
    {title:'供应商数量（按编号）',tab:5,value:all.meta.total,desc:all.data.companies.length+' 家公司 · '+num(total.reversed_lines)+' 条冲销行'},
    {title:'简单周期样本',tab:3,value:total.simple,desc:'全量覆盖 '+share(total.simple,total.lines)}]}
 }
 async function load(n=1,restore=false){
  picker.value=0
  const id=++serial
  busy.value=true;error.value='';state.page=n;result.value=null;variants.value=null;cycles.value=null
  stack.length=0
  if(!restore)state.node=''
  if((graph.value||state.tab===tabs[3])&&!cat.value)state.category=Object.keys(names)[0]
  if(docs.value)state.category=''
  const category=cat.value
  const params:Record<string,string>=category?{category}:{}
  try{
   if(state.tab===tabs[7]||riskTab.value){
    if(!Object.hasOwn(checks.value,state.kind))state.kind=riskTab.value?'early':'year'
    state.category=''
    const data=await api(riskTab.value?'risks':'quality',{kind:state.kind,page:String(n)})
    if(id!==serial)return
    if(riskTab.value){
     if(!denominator.value){
      const groups=await Promise.all(Object.keys(names).filter(k=>k.startsWith('3-way')).map(category=>api('cycles',{category})))
      if(id!==serial)return
      denominator.value=groups.reduce((sum,g)=>sum+g.data.quality.simple,0)
     }
     result.value=data
     readReviews(data.data.rows)
    }else result.value=data
    save()
    if(restore&&state.case)await trace(state.case)
    return
   }
   if(state.tab===tabs[6]){
    Object.assign(state,initial,{tab:tabs[6]})
    board.value=null
    const data=await dashboard()
    if(id===serial){board.value=data;save()}
    return
   }
   const c=category?await api('cycles',params):null
   if(id!==serial)return
   if(!c?.data.quality.ses&&state.scope==='ses')state.scope='all'
   const paging={page:String(n),page_size:'12'}
   const [r,v]=await Promise.all([
    supplier.value?api('suppliers',{...params,...paging,sort:state.order,...(state.company?{company:state.company}:{})}):
    graph.value?api('dfg',{category,scope:state.scope,policy:state.policy,time_mode:state.mode}):
    docs.value?(state.doc?api('documents/'+encodeURIComponent(state.doc)):api('documents',paging)):
    state.tab===tabs[3]?c:state.tab===tabs[1]?api('early',params):
    api('items',{...params,...paging,...(state.vendor?{vendor:state.vendor}:{}),...(state.company?{company:state.company}:{}),...(state.term?{q:state.term}:{})}),
    graph.value?api('variants',{category,definition:state.definition,policy:state.policy}):null])
   if(id!==serial)return
   if(supplier.value)companies.value=r.data.companies
   if(work.value)readReviews(r.data);result.value=r;variants.value=v?.data;cycles.value=c;save()
   if(restore&&state.case)await trace(state.case)
  }catch(e){if(id===serial)error.value=e.message}finally{if(id===serial)busy.value=false}
 }
 function change(t:string){state.company='';state.vendor='';state.tab=t;state.doc='';state.term='';state.scope='all';state.early='all';state.status='全部';load()}
 function choose(k:string){state.category=k;change(tabs[0])}
 function documentPage(doc:string){state.doc=doc;load(state.page)}
 function locate(step:string, pair=false){
  const d=dialog.value
  if(!d?.open||(!riskTab.value&&state.tab!==tabs[7]))return
  const marks=Array.from(d.querySelectorAll<HTMLLIElement>('li.proof'))
  const target=marks.find(li=>String(li.value)===step)
  if(!target)return
  const rect=d.getBoundingClientRect()
  const header=d.querySelector('.evidence-nav')?.getBoundingClientRect().height||0
  const available=d.clientHeight-header
  const bounds=target.getBoundingClientRect()
  const top=Math.min(...marks.map(li=>li.getBoundingClientRect().top))
  const bottom=Math.max(...marks.map(li=>li.getBoundingClientRect().bottom))
  const center=pair&&bottom-top<available-16?(top+bottom)/2:(bounds.top+bounds.bottom)/2
  d.scrollTop+=center-(rect.top+d.clientTop+header+available/2)
 }
 async function trace(k:string){
  const id=++traceSerial,view=serial
  try{const r=await api('items/'+encodeURIComponent(k)+'/events')
   if(id!==traceSerial||view!==serial)return
   if(riskTab.value&&!rows.value.rows.some((r:any)=>r.case_id===k&&String(r.seq)===state.seq&&String(r.related_seq)===state.related))throw Error('当前页没有对应证据，请重新选择采购行')
   events.value=r.data;state.case=k;feedback.value='';note.value=record(k).note;decision.value=record(k).status;save()
   await nextTick()
   if(id!==traceSerial||view!==serial||!dialog.value)return
   dialog.value.showModal()
   dialog.value.scrollTop=0
   locate(state.seq,true)
  }catch(e){error.value=e.message}
 }
 function close(){state.seq='';state.related='';state.case='';save()}
 async function start(){
  try{
   summary.value=(await api('meta')).data
   const p=new URLSearchParams(location.search)
   for(const k of Object.keys(initial))if(p.has(k))(state as any)[k]=p.get(k)
   state.page=Math.max(1,Number(state.page)||1)
   if(!tabs.includes(state.tab))state.tab=tabs[0]
   if(!Object.hasOwn(names,state.category))state.category=''
   await load(state.page,true)
  }catch(e){error.value=e.message}
 }
 start()
 return {denominator,riskTab,locate,picker,checks,evidence,board,openPanel,supplier,share,companies,drill,goBack,days,recorded,dirty,requestClose,record,commit,note,decision,feedback,documents,pending,statuses,current,gap,proof,download,rules,tabs,state,summary,version,error,busy,result,cycles,variants,events,dialog,graph,docs,rows,early,focus,explore,near,strict,unit,count,cat,num,date,pct,names,label:(a:string)=>labels[a]||a,trace,load,change,choose,documentPage,close,save,
 reset:()=>{Object.assign(state,{...initial,tab:state.tab});load()},retry:()=>location.reload()}
}}).mount('#app')
