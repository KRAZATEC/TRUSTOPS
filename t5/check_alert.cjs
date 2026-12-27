// Run the workflow projection against controlled fixtures without deploying n8n.
const {randomUUID}=require('node:crypto')
const assert=require('node:assert/strict')
const workflow=require('./WF-16.json')
assert.equal(workflow.active,false)
const code=workflow.nodes.find(n=>n.type==='n8n-nodes-base.code').parameters.jsCode
const run=new Function('$input',code)
const alert={id:randomUUID(),event_id:randomUUID(),job_id:randomUUID(),correlation_id:randomUUID(),
             status:'failed',code:'LEASE_EXPIRED',attempt:4}
function project(input){return run({all:()=>[{json:input}]})[0].json}
assert.deepEqual(project({...alert,filename:'private.pdf',grant:'secret'}),{...alert,channel:'operations'})
assert.equal(project({...alert,code:'PERMISSION'}).channel,'security')
assert.throws(()=>project({...alert,code:'private.pdf'}))
console.log('WF-16 safe projection and routing PASS')
