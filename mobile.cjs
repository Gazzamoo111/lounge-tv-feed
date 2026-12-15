const {chromium}=require('playwright'),assert=require('assert');
(async()=>{
const {service}=await import('./Household/activation/server.mjs')
const {issue,server}=service('http://127.0.0.1:8871');server.listen(8871,'127.0.0.1')
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']})
try{
const page=await browser.newPage({viewport:{width:360,height:780}})
page.on('pageerror',e=>console.log(String(e)))
const {url,pin}=issue({name:'Jo',prepared:true,device:0,user:'alpha',password:'dummy-pass'})
await page.goto(url);await page.fill('#pin',pin);await page.click('#unlock button');await page.waitForSelector('#account',{timeout:2000})
assert(!page.url().includes('#'));assert.equal(await page.textContent('#pass'),'dummy-pass')
for(let n=0;n<9;n++){
 await page.selectOption('#device',{index:n})
 for(let flag of ['own','ready']){
 await page.click('#'+flag)
 assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth))
 assert.equal(await page.locator('#download').isVisible(),n<3&&flag==='own')
 await page.locator('.step').first().click()
 assert.equal(await page.locator('#bar').evaluate(x=>x.value),1)
 }
}
console.log('18 mobile flows, household claim and download gates pass')
}finally{await browser.close();server.close()}
})()
