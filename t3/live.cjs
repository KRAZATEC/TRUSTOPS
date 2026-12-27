// Isolated synthetic Keycloak enrollment and Mailpit round trip.
const chromium=require('@sparticuz/chromium')
const pw=require('playwright-core')
const crypto=require('node:crypto')
const password=require('fs').readFileSync('/tmp/password','utf8')
function otp(secret){
 const buf=Buffer.alloc(8)
 buf.writeBigUInt64BE(BigInt(Math.floor(Date.now()/30000)))
 const digest=crypto.createHmac('sha1',secret).update(buf).digest()
 return String((digest.readUInt32BE(digest[19]&15)&0x7fffffff)%1000000).padStart(6,'0')
}
;(async()=>{
 const browser=await pw.chromium.launch({args:['--disable-gpu'],executablePath:await chromium.executablePath()})
 let page
 async function enter(name){
  page=await browser.newPage({ignoreHTTPSErrors:true})
  page.setDefaultTimeout(13000)
  await page.goto('https://localhost:8443/')
  await page.getByText('Sign in with Keycloak').click()
  await page.locator('#username').fill(name+'@example.com')
  await page.locator('#password').fill(password)
  await page.locator('#kc-login').click()
  const secret=await page.locator('input[name=totpSecret]').inputValue()
  await page.locator('#totp').fill(otp(secret))
  await page.locator('#userLabel').fill('Lab device')
  await page.locator('button[type=submit],input[type=submit]').first().click()
  await page.getByText('Set up your workspace').waitFor()
  console.log('Keycloak OTP and OIDC login PASS')
 }
 try{
  await enter('owner')
  await page.locator('aside').getByText('Create workspace').click()
  await page.getByLabel('Organization name').fill('Atlas Labs')
  await page.getByLabel('Workspace slug').fill('atlas-labs')
  await page.locator('form .primary').click()
  await page.getByText('Invite member',{exact:true}).click()
  await page.getByLabel('Email address').fill('guest@example.com')
  await page.getByLabel('Workspace role').selectOption('contributor')
  await page.getByText('Send invitation').click()
  await page.getByRole('status').waitFor()
  const mailbox='http://127.0.0.1:8025/api/v1/'
  const inbox=await (await fetch(mailbox+'messages')).json()
  const letter=await (await fetch(mailbox+'message/'+inbox.messages[0].ID)).json()
  const code=letter.Text.trim().split(/\s+/).pop()
  await enter('guest')
  await page.locator('aside').getByText('Join workspace').click()
  await page.getByLabel('Invitation code').fill(code)
  await page.locator('form .primary').click()
  await page.locator('b',{hasText:'Contributor'}).waitFor()
  console.log('Real SMTP invitation, Mailpit capture, workspace creation and acceptance PASS')
 }catch(e){
  console.error('Stage failed',e.message.split('\n')[0],new URL(page.url()).pathname)
  console.error('Visible structure',await page.locator('input,button,h1,[role=alert]').evaluateAll(nodes=>nodes.map(n=>n.id||n.name||n.tagName)))
  process.exitCode=1
 }finally{await browser.close()}
})()
