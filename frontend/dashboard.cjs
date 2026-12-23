const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
const b=await chromium.launch({channel:'msedge'})
try{
 const p=await b.newPage();p.setDefaultTimeout(8000)
 const home=()=>p.getByRole('button',{name:'管理驾驶舱',exact:true}).click()
 await p.goto('http://127.0.0.1:8766/app/?tab=管理驾驶舱')
 await p.locator('.overview').waitFor()
 assert.deepEqual(await p.locator('.overview b').allTextContents(),['76,349','1,595,923','1,975','151,360'])
 console.log(await p.locator('.compare').allInnerTexts())
 for(let j=0;j<2;j++){
  await p.locator('.checklink').nth(j).click()
  await p.getByText(j?'共 13 行':'共 3 行').waitFor()
  await home()
 }
 await p.locator('.compare').first().click()
 await p.locator('tbody tr').first().waitFor()
 await home()
 const s=await p.locator('.link').first().innerText()
 await p.locator('.link').first().click()
 await p.locator('tbody tr').first().waitFor()
 assert((await p.locator('tbody tr').allTextContents()).every(t=>t.includes(s.split(' ')[0])))
 console.log('Dashboard OK')
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
