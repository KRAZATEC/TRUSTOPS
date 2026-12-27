const row=JSON.parse(require('fs').readFileSync(0,'utf8'))
const run=new Function('$input',require('./WF-02.json').nodes[1].parameters.jsCode)
const observe=body=>run({first:()=>({json:{body}})})[0].json
require('assert').throws(()=>observe({...row,read_grant:'canary'}))
process.stdout.write(JSON.stringify(observe(row)))
