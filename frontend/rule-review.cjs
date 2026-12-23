const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('fs')
;(async()=>{
const b=await chromium.launch({channel:'msedge'})
try{
 const p=await b.newPage();p.setDefaultTimeout(6000)
 const root='http://127.0.0.1:8766/'
 const list=async kind=>{
  let found=[]
  for(let page=1;;page++){
   let x=await (await p.request.get(root+'api/v1/risks?kind='+kind+'&page_size=100&page='+page)).json()
   found.push(...x.data.rows)
   if(!x.meta.has_next)return found
  }
 }
 const price=await list('price'),qty=await list('quantity')
 const key=price.find(r=>qty.some(q=>q.case_id===r.case_id)).case_id
 const open=async(kind,arr,k)=>{
  const j=arr.findIndex(x=>x.case_id===k)
  await p.goto(root+'app/?tab=规则核查&kind='+kind+'&page='+(1+Math.floor(j/12)))
  await p.getByText(/16 \/ 151,360/).waitFor()
  await p.locator('.link').filter({hasText:k}).click()
  await p.getByText('填写复核').click()
 }
 const click=name=>p.getByRole('button',{name,exact:true}).click()
 const gr=await list('cancel_gr'),ir=await list('cancel_ir')
 for(const [kind,arr,k] of [['price',price,key],['quantity',qty,key],['cancel_gr',gr,gr[0].case_id],['cancel_ir',ir,ir[0].case_id],['early',await list('early'),'2000013508_00001']]){
  await open(kind,arr,k)
  assert.equal(await p.locator('textarea').inputValue(),'')
  await p.getByLabel('处理结论').selectOption('需补证')
  await click('保存复核');await p.getByText('请填写复核依据').waitFor()
  await p.locator('textarea').fill(kind);await click('保存复核')
  await p.reload();await p.locator('textarea').waitFor()
  assert.equal(await p.locator('textarea').inputValue(),kind)
  const [d]=await Promise.all([p.waitForEvent('download'),click('导出证据 · JSON')])
  const x=JSON.parse(fs.readFileSync(await d.path(),'utf8'))
  assert.equal(x.records[0].review.note,kind)
  assert(x.records[0].events.every(e=>e.case_id===k))
  assert.equal(x.rules,kind==='early'?'PF-CLEAR-1.0':'PF-REVIEW-1.0:'+kind)
  await click('关闭')
 }
 await p.goto(root+'app/?tab=清账待查')
 await p.locator('.link').filter({hasText:'2000013508_00001'}).click()
 assert.equal(await p.locator('textarea').inputValue(),'early')
 await click('关闭')
 await open('price',price,key)
 assert.equal(await p.locator('textarea').inputValue(),'price')
 console.log('Isolation OK',key)
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

