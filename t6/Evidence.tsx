import React, {useState,useEffect,FormEvent} from 'react'
import Review from './Review'
import {UploadCloud, FileText, RefreshCw, X, CheckCircle2} from 'lucide-react'

type DocumentRow={id:string,title:string,category:string,current_version:string,number:number,
                  sensitivity:string,processing:string,review:string}
type Workspace={id:string,role:string,membership_id:string}
type Props={org:Workspace,csrf:string,members:{id:string,display_name:string,state:string}[]}
type Ticket={session_id:string,version_id:string,document_id:string,put_url:string,
             required_headers:Record<string,string>}
const warning='Confirming this replacement immediately disables the current evidence, even if processing fails or review rejects it. There is no automatic rollback.'

export default function Evidence({org,csrf,members}:Props){
 const [rows,setRows]=useState<DocumentRow[]>([])
 const [selected,setSelected]=useState<DocumentRow>()
 const [target,setTarget]=useState<DocumentRow|null>()
 const [phase,setPhase]=useState('')
 const [message,setMessage]=useState('')
 const [error,setError]=useState('')
 const [reload,setReload]=useState(0)
 const [file,setFile]=useState<File>()
 const [agreed,setAgreed]=useState(false)
 const manage=['owner','security_admin'].includes(org.role)
 const allowed=org.role!=='viewer'

 async function call(path:string,body?:unknown,key?:string){
  const response=await fetch('/api/v1/documents'+path,{
    method:body?'POST':'GET',body:body?JSON.stringify(body):undefined,
    headers:{'X-Organization-ID':org.id,...(body?{'Content-Type':'application/json',
      'X-CSRF-Token':csrf,'Idempotency-Key':key!}:{})}})
  const data=await response.json()
  if(!response.ok){
    const text:Record<number,string>={409:'The current version or its status changed. Refresh and try again.',
     410:path.endsWith('/download')?'Download expired. Request a new link.':'Upload expired. Start a new upload.',
     422:path.endsWith('/review')?'Check the decision and reason.':'Check the PDF, file size and dates.',
     429:'Upload limit reached. Wait a minute before retrying.',503:'Storage is unavailable. Try again later.'}
    throw Error(text[response.status]||data.error?.message||'Upload failed')
  }
  return data
 }

 useEffect(()=>{
  let active=true
  async function load(){
   let list:DocumentRow[]=[],cursor=''
   do{
    const data=await call(cursor?'?cursor='+cursor:'')
    list=list.concat(data.items)
    cursor=data.next_cursor
   }while(cursor&&active)
   if(active)setRows(list)
  }
  load().catch(e=>{if(active){setRows([]);setError(e.message)}})
  return ()=>{active=false}
 },[org.id,reload])

 function open(row:DocumentRow|null|undefined){
  setTarget(row);setFile(undefined);setError('');setAgreed(false);setMessage('')
 }
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault()
  if(!file||phase||target&&!agreed)return
  const form=new FormData(e.currentTarget)
  setError('')
  try{
   if(!/\.pdf$/i.test(file.name)||file.type!=='application/pdf'||file.size<1||file.size>10485760)
    throw Error('Choose a PDF of up to 10 MiB.')
   setPhase('Checking PDF…')
   const bytes=await file.arrayBuffer()
   if(new TextDecoder().decode(bytes.slice(0,5))!=='%PDF-')throw Error('The file has no PDF signature.')
   const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
                       b=>b.toString(16).padStart(2,'0')).join('')
   const fields={filename:file.name,content_type:file.type,size_bytes:file.size,sha256:hash,
    effective_on:form.get('effective'),review_due:form.get('due')||null,expires_on:form.get('expiry')||null}
   const details=target?{expected_current_version_id:target.current_version}:
    {title:form.get('title'),category:form.get('category'),owner_id:form.get('owner'),sensitivity:form.get('sensitivity')}
   setPhase('Reserving upload…')
   const ticket:Ticket=await call(target?'/'+target.id+'/versions':'/upload-sessions',
                                  {...fields,...details},crypto.randomUUID())
   setPhase('Uploading PDF…')
   const headers={...ticket.required_headers}
   delete headers['Content-Length'] // Browser computes this from the File.
   const put=await fetch(ticket.put_url,{method:'PUT',body:file,headers,credentials:'omit',
                    redirect:'error',referrerPolicy:'no-referrer'})
   if(!put.ok)throw Error('Storage rejected the upload. Start again with the original PDF.')
   setPhase('Verifying upload…')
   const confirm={session_id:ticket.session_id,version_id:ticket.version_id,
      ...(target?{expected_current_version_id:target.current_version,acknowledge_immediate_invalidation:true}:{})}
   const key=crypto.randomUUID()
   const send=()=>call('/'+ticket.document_id+'/confirm-upload',confirm,key)
   try{await send()}catch(ex){if(ex instanceof TypeError)await send();else throw ex}
   open(undefined);setSelected(undefined);setMessage('PDF verified. Processing is pending.');setReload(n=>n+1)
  }catch(ex:any){setError(ex instanceof TypeError?'Connection interrupted. Refresh to check the current version.':ex.message)}
  finally{setPhase('')}
 }
 return <>
 {selected?<Review doc={selected.id} membership={org.membership_id} call={call}
   replace={manage?(current_version,number)=>open({...selected,current_version,number}):undefined} back={()=>{setSelected(undefined);setReload(n=>n+1)}}/>:<>
 <header><div><h1>Evidence</h1><p>Upload searchable PDFs and track current versions.</p></div>
 <div className="flex gap-2"><button aria-label="Refresh evidence" onClick={()=>{setError('');setReload(n=>n+1)}}><RefreshCw/></button>
 {allowed&&<button className="primary" onClick={()=>open(null)}><UploadCloud/>Upload PDF</button>}</div></header>
 {message&&<p role="status"><CheckCircle2/>{message}</p>}
 {target===undefined&&error&&<p role="alert">{error}</p>}
 <section className="card">{!rows.length?<div className="empty"><div className="tile"><FileText/></div>
 <h2>No evidence yet</h2><p>Confirmed documents will appear here.</p></div>:rows.map(row=>
 <div className="event flex-wrap" key={row.id}><FileText/><div className="flex-1 min-w-0 break-words"><b>{row.title}</b>
 <p>{row.category} · {row.sensitivity} · Version {row.number}</p></div>
 <span className="pill">{row.processing.replaceAll('_',' ')}</span>
 <button className="link" onClick={()=>{open(undefined);setSelected(row)}}>Inspect</button>
 {manage&&<button onClick={()=>open(row)}>Replace PDF</button>}</div>)}</section></>}
 {target!==undefined&&<div className="overlay"><form role="dialog" aria-label="Evidence upload" onSubmit={submit}>
 <header><h2>{target?'Replace PDF':'Upload PDF'}</h2><button type="button" aria-label="Close" disabled={!!phase} onClick={()=>open(undefined)}><X/></button></header>
 <fieldset disabled={!!phase}>
 {target?<p>{target.title} · Version {target.number}</p>:<>
 <label>Title<input name="title" maxLength={512} required/></label>
 <label>Category<input name="category" maxLength={128} required/></label>
 <div className="grid grid-cols-2 gap-3"><label>Owner<select name="owner"><option value={org.membership_id}>Me</option>
 {members.filter(m=>m.state==='active'&&m.id!==org.membership_id).map(m=><option value={m.id} key={m.id}>{m.display_name}</option>)}</select></label>
 <label>Sensitivity<select name="sensitivity"><option value="confidential">Confidential</option>
 {org.role!=='contributor'&&<option value="restricted">Restricted</option>}</select></label></div></>}
 <label>PDF file · up to 10 MiB<input type="file" accept="application/pdf,.pdf" required onChange={e=>setFile(e.target.files?.[0])}/></label>
 <label>Effective date<input type="date" name="effective" required defaultValue={new Date().toISOString().slice(0,10)}/></label>
 <div className="grid grid-cols-2 gap-3"><label>Review due<input type="date" name="due"/></label>
 <label>Expiry date<input type="date" name="expiry"/></label></div>
 {target&&<label className="rounded-lg bg-amber-50 p-3 text-amber-950"><input type="checkbox" className="!inline !w-auto mr-2"
 required checked={agreed} onChange={e=>setAgreed(e.target.checked)}/>{warning}</label>}
 </fieldset>
 {error&&<p role="alert">{error}</p>}
 <button disabled={!file||!!phase||!!target&&!agreed} className="primary">{phase||(target?'Confirm replacement':'Upload and verify')}</button>
 </form></div>}
 </>
}
