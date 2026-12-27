const chromium=require('@sparticuz/chromium')
const pw=require('playwright-core')
const {sid,url,pdf}=JSON.parse(require('fs').readFileSync(0,'utf8'))
;(async()=>{
 const browser=await pw.chromium.launch({args:['--disable-gpu'],executablePath:await chromium.executablePath(),headless:true})
 try{
  const page=await browser.newPage({ignoreHTTPSErrors:true})
  await page.context().addCookies([{name:'__Host-trustops',value:sid,url,secure:true,httpOnly:true}])
  page.on('response',r=>{if(r.status()>=400)console.log('Browser response',r.status(),r.request().method())})
  await page.goto(url)
  await page.getByRole('button',{name:'Evidence',exact:true}).click()
  await page.getByRole('button',{name:'Upload PDF'}).click()
  await page.locator('[name=title]').fill('Browser policy')
  await page.locator('[name=category]').fill('Security')
  const row=page.locator('.event').filter({hasText:'Browser policy'})
  for(const version of [1,2]){
   if(version===2)await row.getByText('Replace PDF').click()
   await page.locator('[type=file]').setInputFiles({name:'browser.pdf',mimeType:'application/pdf',buffer:Buffer.from(pdf,'base64')})
   if(version===2){
    await page.getByText(/immediately disables/).waitFor()
    if(!await page.getByText('Confirm replacement').isDisabled())throw Error('Missing acknowledgement gate')
    await page.getByRole('checkbox').check()
   }
   await page.getByText(version===1?'Upload and verify':'Confirm replacement').click()
   await row.getByText(new RegExp('Version '+version)).waitFor()
  }
  console.log('Chromium PDF upload and acknowledged replacement PASS')
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message.split('https://')[0]);process.exitCode=1})
