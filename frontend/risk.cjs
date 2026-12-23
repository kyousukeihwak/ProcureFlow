const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
 const b=await chromium.launch({channel:'msedge'})
 try{
 const p=await b.newPage();p.setDefaultTimeout(7000)
 await p.goto('http://127.0.0.1:8766/app/?tab=规则核查')
 await p.locator('.overview').waitFor()
 assert.deepEqual(await p.locator('.overview b').allTextContents(),['16','861','2,430','233','417'])
 for(let i=0;i<5;i++){
  await p.locator('.overview button').nth(i).click()
  await p.locator('.link').first().click()
  await p.locator('dialog .proof').nth(1).waitFor()
  if(i===1){await p.reload();await p.locator('dialog .proof').nth(1).waitFor()}
  await p.keyboard.press('Escape')
 }
 await p.getByRole('button',{name:'下一页'}).click()
 await p.getByText(/第 2 页/).waitFor()
 console.log('Risk OK')
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
