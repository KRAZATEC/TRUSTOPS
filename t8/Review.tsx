import React,{useEffect,useState,useRef} from 'react'
import {ArrowLeft,ChevronLeft,ChevronRight,CheckCircle2,Download,FileText,History,ShieldCheck,XCircle} from 'lucide-react'

type Decision={state:string,reviewer:string,decided_at:string}
type Version={id:string,document_id:string,current_version:string,title:string,category:string,
 sensitivity:string,number:number,processing:string,review:string,code:string|null,page_count:number|null,
 scan:string,extraction:string,revision:number,item_id:string,uploader:string,readable:boolean,
 confirmed_at:string,effective_on:string,review_due:string,expires_on:string|null,
 decision:Decision|null,provenance:{sha256:string,size_bytes:number,acknowledged:boolean}|null,
 predecessor:string|null,superseded_by:string|null}
type Detail=Version & {can_review:boolean,guidance?:string,pages?:{page_number:number,blank:boolean,sha256:string}[],
 chunks?:{chunk_index:number,start_offset:number,end_offset:number,text:string}[],next_cursor?:string}
type Props={doc:string,membership:string,call:(path:string,body?:unknown,key?:string)=>Promise<any>,
 back:()=>void,replace?:(version:string,number:number)=>void}
const pretty=(value:string)=>value.replaceAll('_',' ')
const date=(value:string)=>new Date(value).toLocaleString()
const status=(v:Version)=>v.code?pretty(v.code.toLowerCase()):v.review==='pending'?'Awaiting review':pretty(v.processing)

export default function Review({doc,membership,call,back,replace}:Props){
 const [history,setHistory]=useState<Version[]>([])
 const [version,setVersion]=useState('')
 const [page,setPage]=useState(1)
 const [detail,setDetail]=useState<Detail>()
 const [message,setMessage]=useState('')
 const [error,setError]=useState('')
 const [busy,setBusy]=useState(false)
 const [reason,setReason]=useState('')
 const [choice,setChoice]=useState('')
 const [refresh,setRefresh]=useState(0)
 const pending=useRef({body:'',key:''})
 const base='/'+doc
 const current=history.find(v=>v.id===v.current_version)
 const path=base+'/versions/'+version
 useEffect(()=>{
  let active=true
  async function load(){
   let cursor='',list:Version[]=[]
   do{
    const data=await call(base+(cursor?'?cursor='+cursor:''))
    list=list.concat(data.items)
    cursor=data.next_cursor
   }while(cursor&&active)
   if(active){
    setHistory(list.sort((a,b)=>b.number-a.number))
    setVersion(old=>old||list[0].current_version)
   }
  }
  load().catch(e=>{if(active)setError(e.message)})
  return ()=>{active=false}
 },[doc,refresh])
 useEffect(()=>{
  if(!version)return
  let active=true
  async function load(){
   const query=path+'?page_number='+page+'&limit=100'
   const data:Detail=await call(query)
   if(active)setDetail(data)
  }
  load().catch(e=>{if(active)setError(e.message)})
  return ()=>{active=false}
 },[version,page,refresh])
 function change(id:string,n=1){
  setDetail(undefined);setError('');setMessage('')
  if(id!==version){setChoice('');setReason('')}
  setVersion(id);setPage(n)
 }
 async function decide(){
  if(!detail||!choice||!reason.trim()||busy)return
  setError('');setBusy(true)
  const body={version_id:version,item_id:detail.item_id,expected_revision:detail.revision,outcome:choice,reason}
  if(pending.current.body!==JSON.stringify(body))pending.current={body:JSON.stringify(body),key:crypto.randomUUID()}
  try{
   const saved=await call(base+'/review',body,pending.current.key)
   setMessage('Version '+detail.number+' '+saved.state+'. The decision has been recorded.')
   setReason('');setChoice('');setDetail(undefined);setRefresh(x=>x+1)
  }catch(e:any){setError(e.message);setDetail(undefined);setRefresh(x=>x+1)}
  finally{setBusy(false)}
 }
 async function download(){
  setError('');setBusy(true)
  try{
   const {get_url}=await call(path+'/download',{},crypto.randomUUID())
   const link=document.createElement('a')
   link.href=get_url;link.rel='noreferrer';link.referrerPolicy='no-referrer';link.click()
  }catch(e:any){setError(e.message);setDetail(undefined);setRefresh(x=>x+1)}
  finally{setBusy(false)}
 }
 const marker=detail?.pages?.find(p=>p.page_number===page)
 return <div className="review">
 <button className="link mb-4" disabled={busy} onClick={back}><ArrowLeft/>All evidence</button>
 {error&&<p role="alert">{error}</p>}
 {message&&<p role="status"><CheckCircle2/>{message}</p>}
 {!detail&&!error&&<p role="status">Loading version…</p>}
 {detail&&<>
 <header><div className="min-w-0"><h1 className="break-words">{detail.title}</h1>
 <p>{detail.category} · {detail.sensitivity} · Version {detail.number}</p></div>
 <div className="flex flex-wrap gap-2">
 {detail.readable&&<button className="primary" disabled={busy} onClick={download}><Download/>Download PDF</button>}
 {replace&&detail.id===detail.current_version&&current?.id===detail.id&&<button disabled={busy} onClick={()=>replace(detail.id,detail.number)}>Replace PDF</button>}
 </div></header>
 <div className="grid gap-x-5 lg:grid-cols-[minmax(0,1fr)_280px]">
 <div className="min-w-0">
 <section className="card">
 <header><FileText size={20}/><h2>Source inspection</h2>
 <span className={'ml-auto pill capitalize '+(detail.review==='approved'?'active':'')}>{status(detail)}</span></header>
 {detail.readable&&marker?<>
 <div className="flex items-center gap-2 border-y bg-slate-50 px-4 py-2">
 <button disabled={page===1||busy} aria-label="Previous page" onClick={()=>change(version,page-1)}><ChevronLeft/></button>
 <select aria-label="Source page" className="bg-white border rounded p-2 min-w-0" value={page} disabled={busy}
 onChange={e=>change(version,Number(e.target.value))}>
 {detail.pages!.map(p=><option key={p.page_number} value={p.page_number}>Page {p.page_number}{p.blank?' · Blank':''}</option>)}</select>
 <span className="text-sm text-slate-500">of {detail.page_count}</span>
 <button disabled={page===detail.page_count||busy} aria-label="Next page" onClick={()=>change(version,page+1)}><ChevronRight/></button>
 </div>
 <div className="p-6 max-h-[60vh] overflow-auto">
 {marker.blank?<p>No searchable text on this page.</p>:detail.chunks?.map(c=>
 <div className="mb-5" key={c.chunk_index}>
 <small>CHUNK {c.chunk_index+1} · OFFSETS {c.start_offset}–{c.end_offset}</small>
 <div className="mt-2 whitespace-pre-wrap break-words leading-7" dir="auto">{c.text}</div></div>)}
 </div>
 <details className="border-t p-4 text-xs text-slate-600"><summary className="cursor-pointer">Page SHA-256</summary>
 <code className="break-all">{marker.sha256}</code></details>
 </>:<div className="p-6 border-t"><b>{detail.superseded_by?'Historical version':'Source unavailable'}</b>
 <p>{detail.guidance||(detail.superseded_by?'A newer version replaced this evidence.':detail.review==='rejected'?
 'Rejected sources cannot be opened.':detail.processing==='pending'||detail.processing==='processing'?
 'Processing is in progress. Return to the list and refresh to check again.':'Only eligible versions can be opened by authorised members.')}</p></div>}
 </section>
 {detail.can_review?<form className="card !max-w-none !mt-5" onSubmit={e=>{e.preventDefault();decide()}}>
 <h2>Independent review</h2><p>Your decision is final for version {detail.number}.</p>
 <div className="flex gap-3 mt-4">{['approved','rejected'].map(x=>
 <button type="button" key={x} aria-pressed={choice===x} disabled={busy} onClick={()=>setChoice(x)}
 className={'border flex-1 justify-center '+(choice===x?(x==='approved'?'bg-teal-50 border-teal-600 text-teal-800':'bg-red-50 border-red-600 text-red-800'):'')}>
 {x==='approved'?<><CheckCircle2/>Approve</>:<><XCircle/>Reject</>}</button>)}</div>
 <label>Reason<textarea required maxLength={2000} rows={3} disabled={busy}
 className="block border rounded-lg w-full mt-2 p-3 font-normal" value={reason} onChange={e=>setReason(e.target.value)}/></label>
 <button className="primary" disabled={busy||!choice||!reason.trim()}><ShieldCheck/>{busy?'Saving…':'Record decision'}</button></form>:
 detail.decision?<section className="card p-5"><h2 className="capitalize">{detail.decision.state}</h2>
 <p>{date(detail.decision.decided_at)} · Reviewer {detail.decision.reviewer.slice(0,8)}</p></section>:
 detail.uploader===membership&&detail.readable?<p>Another reviewer must decide this version because you uploaded it.</p>:null}
 </div>
 <div className="min-w-0">
 <section className="card p-5 text-sm"><h2>Version details</h2>
 <dl className="mt-4 grid grid-cols-[auto_1fr] gap-3">
 {Object.entries({'Scan':pretty(detail.scan),'Extraction':pretty(detail.extraction),'Pages':detail.page_count??'—',
 'Effective':detail.effective_on,'Review due':detail.review_due,'Expires':detail.expires_on||'None',
 'Uploader':detail.uploader===membership?'You':detail.uploader.slice(0,8)}).map(([k,v])=>
 <React.Fragment key={k}><dt className="text-slate-500">{k}</dt><dd className="text-right capitalize">{v}</dd></React.Fragment>)}</dl>
 {detail.provenance&&<details className="border-t mt-4 pt-3"><summary className="cursor-pointer">File SHA-256</summary>
 <code className="text-xs break-all">{detail.provenance.sha256}</code><p>{detail.provenance.size_bytes.toLocaleString()} bytes</p></details>}
 </section>
 <section className="card"><header><History size={18}/><h2>Version history</h2></header>
 {history.map(v=><button key={v.id} disabled={busy||v.id===version} aria-current={v.id===version?'true':undefined}
 className={'w-full border-t !rounded-none !px-5 !py-3 text-left '+(v.id===version?'bg-teal-50 text-teal-900 !opacity-100':'')}
 onClick={()=>change(v.id)}><div>Version {v.number}{v.current_version===v.id?' · Current':''}
 <p className="font-normal text-xs capitalize">{status(v)}{v.superseded_by?' · Superseded':''}</p></div>
 <ChevronRight className="ml-auto"/></button>)}</section>
 </div></div></>}
 </div>
}
