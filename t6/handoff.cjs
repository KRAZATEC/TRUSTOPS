const node=require('./WF-01.json').nodes.find(n=>n.type==='n8n-nodes-base.code')
const run=new Function('$input','$execution',node.parameters.jsCode)
function processBody(body){return run({first:()=>({json:{body}})},{id:'123'})[0].json}
require('node:readline').createInterface({input:process.stdin}).on('line',line=>{
 const event=JSON.parse(line)
 require('node:assert/strict').throws(()=>processBody({...event,key:'private'}))
 console.log(JSON.stringify(processBody(event)))
})
