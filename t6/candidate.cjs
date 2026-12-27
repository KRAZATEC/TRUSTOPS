const {spawn,spawnSync}=require('node:child_process')
const fs=require('node:fs')
const http=require('node:http')
const {randomUUID,randomBytes}=require('node:crypto')
const assert=require('node:assert/strict')
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
fs.mkdirSync('/tmp/instance')
const env={...process.env,HOME:'/tmp/instance',N8N_USER_FOLDER:'/tmp/instance',N8N_DIAGNOSTICS_ENABLED:'false',
 N8N_VERSION_NOTIFICATIONS_ENABLED:'false',N8N_TEMPLATES_ENABLED:'false',N8N_LISTEN_ADDRESS:'127.0.0.1',
 N8N_ENCRYPTION_KEY:randomBytes(32).toString('hex'),N8N_LOG_LEVEL:'info',N8N_SECURE_COOKIE:'false',
 N8N_RUNNERS_ENABLED:'true',N8N_RUNNERS_MODE:'internal',N8N_PUBLIC_API_DISABLED:'true'}
const flow=require('/tmp/WF-01.json')
flow.id='intakeLabWorkflow'
const credentials=['X-WF01-Key','X-WF01-Callback'].map((name,i)=>({
 id:'t6credential000'+i,name,type:'httpHeaderAuth',data:{name,value:randomBytes(32).toString('hex')}}))
for(const [i,node] of [flow.nodes[0],flow.nodes[2]].entries()){
 const {id,name}=credentials[i]
 node.credentials={httpHeaderAuth:{id,name}}
}
flow.nodes[2].parameters.url='http://127.0.0.1:9444/internal/v1/jobs/document-processing'
function run(...args){
 const out=spawnSync('n8n',args,{env,encoding:'utf8',timeout:120000})
 if(out.status!==0)throw Error(args[0]+' failed '+(out.stdout+out.stderr).replace(/[0-9a-f]{32,}/gi,'[redacted]').slice(-600))
}
const statusFlow=fs.existsSync('/tmp/WF-02.json')?require('/tmp/WF-02.json'):null
if(statusFlow){
 statusFlow.id='extractionLabFlow'
 const credential={id:'t7credential0001',name:'X-WF02-Key',type:'httpHeaderAuth',
   data:{name:'X-WF02-Key',value:randomBytes(32).toString('hex')}}
 statusFlow.nodes[0].credentials={httpHeaderAuth:{id:credential.id,name:credential.name}}
 credentials.push(credential)
}
fs.writeFileSync('/tmp/keys.json',JSON.stringify(credentials),{mode:0o600})
fs.writeFileSync('/tmp/lab.json',JSON.stringify([statusFlow||flow]))
let child,stop=false,calls=0
const event={event_id:randomUUID(),document_id:randomUUID(),organization_id:randomUUID(),
 resource_id:randomUUID(),correlation_id:randomUUID(),occurred_at:new Date().toISOString(),
 event_type:'document.uploaded.v1',resource_type:'document_version',workflow:'WF-01',workflow_version:'1'}
const jobs=new Map()
const server=http.createServer(async(req,res)=>{
 assert.equal(req.headers['x-wf01-callback'],credentials[1].data.value)
 assert.equal(req.url,'/internal/v1/jobs/document-processing')
 let s=''
 for await(const part of req)s+=part
 const body=JSON.parse(s)
 assert.deepEqual(Object.keys(body).sort(),['event_id','execution_id','workflow','workflow_version'])
 assert.equal(body.event_id,event.event_id)
 assert.match(body.execution_id,/^[0-9]+$/)
 calls++
 if(!jobs.has(body.event_id))jobs.set(body.event_id,randomUUID())
 if(stop){child.kill('SIGKILL');res.destroy();return}
 res.setHeader('content-type','application/json')
 res.end(JSON.stringify({job_id:jobs.get(body.event_id)}))
})
async function start(){
 child=spawn('n8n',['start'],{env,stdio:['ignore','pipe','pipe']})
 let log=''
 for(const stream of [child.stdout,child.stderr])stream.on('data',b=>log=(log+b).slice(-800))
 const origin='http://127.0.0.1:5678'
 for(let i=0;i<240;i++){
  if(child.exitCode!==null||child.signalCode||i===239)throw Error('startup failed '+child.exitCode+' '+child.signalCode+' '+log.replace(/[0-9a-f]{32,}/gi,'[redacted]'))
  // Liveness can precede the last SQLite migration on an empty v3 instance.
  if(await fetch(origin+'/healthz/readiness').then(r=>r.ok).catch(()=>false))break
  await sleep(500)
 }
 await sleep(5000)
 console.log('Candidate started')
 return origin
}
async function main(){
 // v3 initializes its active encryption key on first boot. v2 requires
 // exclusive database access for the credential import.
 const version=JSON.parse(fs.readFileSync('/usr/local/lib/node_modules/n8n/package.json','utf8')).version
 assert.ok(['2.50.20','3.7.6'].includes(version),version)
 console.log(statusFlow?'WF-02 candidate':'WF-01 candidate',version)
 if(version==='3.7.6')await start()
 run('import:credentials','--input=/tmp/keys.json')
 if(child)await new Promise(resolve=>{child.once('exit',resolve);child.kill('SIGTERM')})
 run('import:workflow','--input=/tmp/lab.json')
 run('publish:workflow','--id='+(statusFlow||flow).id)
 if(statusFlow){
  const origin=await start()
  const row={job_id:randomUUID(),correlation_id:randomUUID(),attempt:1,status:'succeeded',code:null}
  const post=key=>fetch(origin+'/webhook/trustops-status-v1',{method:'POST',headers:{
   'content-type':'application/json','x-wf02-key':key},body:JSON.stringify(row),signal:AbortSignal.timeout(20000)})
  let denied=await post('incorrect')
  for(let i=0;i<20&&denied.status===404;i++){await sleep(1000);denied=await post('incorrect')}
  assert.ok([401,403].includes(denied.status),'denied status '+denied.status)
  for(const [status,code,route] of [['succeeded',null,'observe'],['retry_wait','PARSER_TIMEOUT','observe'],
        ['quarantined','ACTIVE_CONTENT','WF-16'],['failed','INVALID_PDF','WF-16']]){
   Object.assign(row,{status,code})
   const r=await post(credentials[2].data.value)
   assert.equal(r.status,200)
   assert.deepEqual(await r.json(),{...row,route})
  }
  console.log('WF-02 authenticated status, retry, quarantine and terminal routing PASS')
  return
 }
 console.log('WF-01 import and publish PASS')
 server.listen(9444,'127.0.0.1')
 const origin=await start()
 const send=key=>fetch(origin+'/webhook/trustops-upload-v1',{method:'POST',headers:{
 'content-type':'application/json','x-wf01-key':key},body:JSON.stringify(event),signal:AbortSignal.timeout(20000)})
 let denied=await send('incorrect')
 for(let i=0;i<20&&denied.status===404;i++){
  await sleep(1000)
  denied=await send('incorrect')
 }
 assert.ok([401,403].includes(denied.status),'denied status '+denied.status)
 const valid=async()=>{
  const r=await send(credentials[0].data.value)
  assert.equal(r.status,200,'webhook HTTP '+r.status)
  assert.equal((await r.json()).job_id,jobs.get(event.event_id))
 }
 await valid()
 await Promise.all(Array.from({length:19},valid))
 assert.equal(calls,20)
 assert.equal(jobs.size,1)
 console.log('WF-01 authenticated webhook and 20 callbacks PASS')
 event.event_id=randomUUID()
 stop=true
 await send(credentials[0].data.value).catch(()=>{})
 await sleep(500)
 assert.equal(child.signalCode,'SIGKILL')
 assert.equal(jobs.size,2)
 console.log('WF-01 process stop before callback response PASS')
}
main().catch(e=>{console.error(e.message);process.exitCode=1}).finally(()=>{child?.kill('SIGKILL');server.close()})
