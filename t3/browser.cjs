const chromium = require('@sparticuz/chromium')
const pw = require('playwright-core')
const ids=JSON.parse(require('fs').readFileSync(0,'utf8'))
;(async()=>{
 const browser=await pw.chromium.launch({args:['--disable-gpu'],executablePath:await chromium.executablePath(),headless:true})
 try{
  const page=await browser.newPage({ignoreHTTPSErrors:true})
  const url='https://localhost:8443'
  page.setDefaultTimeout(8000)
  page.on('pageerror',e=>console.error(e.message))
  page.on('request',async r=>{if(r.method()==='POST')console.log('Origin',await r.headerValue('origin'))})
  page.on('response',r=>{if(r.status()>=400)console.log('Browser response',r.status(),new URL(r.url()).pathname)})
  await page.goto(url)
  await page.getByText('Sign in with Keycloak').waitFor()
  async function login(id){
   await page.context().addCookies([{name:'__Host-trustops',value:id,url,secure:true,httpOnly:true}])
   await page.reload()
  }
  await login(ids[0])
  await page.getByText('Invite member',{exact:true}).click()
  await page.locator('input[name=email]').fill('synthetic@example.com')
  await page.getByText('Send invitation').click()
  await page.getByRole('status').waitFor()
  await page.getByText('Audit log',{exact:true}).click()
  await page.getByText('Invitation sent',{exact:true}).first().waitFor()
  await login(ids[1])
  const select=page.getByLabel('Switch workspace')
  for(const [label,role] of [['Atlas Labs','Contributor'],['Beacon','Viewer'],['Atlas Labs','Contributor']]){
   await select.selectOption({label})
   await page.locator('b').getByText(role).or(page.locator('b',{hasText:role})).first().waitFor()
   if(await page.getByText('Invite member').count())throw Error('unexpected control')
  }
  await page.setViewportSize({width:390,height:844})
  await page.getByLabel('Open navigation').click()
  await page.getByText('Join workspace').click()
  await page.getByLabel('Invitation code').waitFor()
  await page.getByLabel('Close',{exact:true}).click()
  await page.getByLabel('Open navigation').click()
  await page.getByLabel('Sign out').click()
  await page.getByText('Welcome back').waitFor()
  console.log('Chromium desktop and mobile workspace flows PASS')
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exit(1)})
