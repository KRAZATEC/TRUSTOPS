import React, {useEffect, useState, FormEvent} from 'react'
import {createRoot} from 'react-dom/client'
import Evidence from './Evidence'
import {FileText} from 'lucide-react'
import {ShieldCheck, Users, Plus, MailPlus, ScrollText, LogOut, ArrowRight, Layers3, ChevronDown, KeyRound, X, Settings2, Globe2, Check, PanelLeft, Building2} from 'lucide-react'

type Session = {display_name:string,csrf:string}
type Org = {id:string,name:string,slug:string,timezone:string,role:string,membership_id:string}
type Member = {id:string,role:string,display_name:string,state:string,revision:number}
type Audit = {id:string,actor:string|null,service:string|null,action:string,target:string,target_type:string,
 occurred_at:string,version_id:string|null,correlation:string,event_id:string|null,job_id:string|null,
 attempt:number|null,result:string}
function AuditLog({events,members}:{events:Audit[],members:Member[]}){
 const [filter,setFilter]=useState('')
 const filtered=events.filter(a=>!filter||[a.target,a.version_id,a.correlation,a.job_id,a.event_id,a.action]
  .some(v=>v?.toLowerCase().includes(filter.toLowerCase().trim())))
 return <section className="card">
 <header><input className="min-w-0 flex-1 border rounded-lg p-2" aria-label="Filter audit log"
 placeholder="Filter by action or identifier" value={filter} onChange={e=>setFilter(e.target.value)}/>
 <span className="count">{filtered.length} events</span></header>
 {filtered.map(a=><div className="event" key={a.id}><ScrollText/>
 <div className="min-w-0 flex-1"><b>{({invite:'Invitation sent',create:'Workspace created',accept:'Invitation accepted',
 change:'Access changed',revoke:'Invitation revoked','evidence.download':'PDF download issued'} as Record<string,string>)[a.action]||title(a.action.replace('.',' '))}</b>
 <p>{members.find(m=>m.id===a.actor)?.display_name||a.service||a.actor} · {a.target_type} {a.target.slice(0,8)} · {a.result}</p>
 <details className="mt-2 text-xs text-slate-600 break-all"><summary className="cursor-pointer">Trace details</summary>
 <p>Request {a.correlation}</p>{a.version_id&&<p>Version {a.version_id}</p>}
 {a.event_id&&<p>Event {a.event_id}</p>}{a.job_id&&<p>Job {a.job_id}</p>}
 {!!a.attempt&&<p>Attempt {a.attempt}</p>}</details></div>
 <time>{new Date(a.occurred_at).toLocaleString()}</time></div>)}
 </section>
}
const roles=['owner','security_admin','reviewer','contributor','viewer']
const title=(s:string)=>s.replaceAll('_',' ').replace(/\b\w/g,x=>x.toUpperCase())
const initials=(s:string)=>s.split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase()
let csrf=''
async function api(path:string, body?:unknown, method='POST', org?:string) {
 const res=await fetch('/api/v1'+path,{method:body?method:'GET',body:body?JSON.stringify(body):undefined,
  headers:{...(body?{'Content-Type':'application/json','X-CSRF-Token':csrf,'Idempotency-Key':crypto.randomUUID()}:{}),
   ...(org?{'X-Organization-ID':org}:{})}})
 if(res.status===204)return
 const data=await res.json()
 if(!res.ok){
  if(res.status===401 && path!='/auth/session')location.reload()
  throw Error(data.error?.message || 'Unable to reach TrustOps')
 }
 return data
}
async function all(path:string,org?:string){
 let items:any[]=[], cursor=''
 do{
  const data=await api(path+cursor,undefined,'GET',org)
  items=items.concat(data.items)
  cursor=data.next_cursor?'?cursor='+data.next_cursor:''
 }while(cursor)
 return items
}
function Brand(){return <div className="brand"><ShieldCheck size={30}/>TrustOps</div>}
function Art(){return <svg className="art" viewBox="0 0 460 340" fill="none" aria-hidden="true">
 <defs><pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="4" cy="4" r="1" fill="#96ede0" opacity=".38"/></pattern></defs>
 <rect width="460" height="340" fill="url(#dots)"/>
 {[120,60,0].map((y,i)=><g key={y} transform={'translate(0 '+y+')'}>
 <path d="M60 104L230 18L400 104V122L230 208L60 122Z" fill={['#18565a','#168879','#50d8bb'][i]} stroke="#83f4d5"/>
 <path d="M60 104L230 18L400 104L230 190Z" fill={['#114749','#14645f','#123c42'][i]} stroke="#83f4d5"/>
 <path d="M92 104L230 34L368 104L230 174Z" stroke="#83f4d5" opacity=".55" strokeDasharray="4 5"/></g>)}
 <path d="M175 92L230 67L285 92Q282 126 230 146Q178 126 175 92Z" fill="#52e3bd"/>
 <path d="M204 105L224 116L258 93" stroke="#10323b" strokeWidth="8" strokeLinecap="round"/>
 </svg>}
function App(){
 const [user,setUser]=useState<Session|null>(),[orgs,setOrgs]=useState<Org[]>([]),[id,setId]=useState('')
 const [view,setView]=useState('Overview'),[modal,setModal]=useState(''),[person,setPerson]=useState<Member>()
 const [error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false)
 const [members,setMembers]=useState<Member[]>([]),[events,setEvents]=useState<Audit[]>([])
 const [ready,setReady]=useState(false),[mobile,setMobile]=useState(false)
 const org=orgs.find(o=>o.id===id),manage=org && roles.slice(0,2).includes(org.role)
 const path='/organizations/'+id
 async function refresh(preferred:string){
  const list:Org[]=await all('/organizations')
  setOrgs(list)
  const next=list.find(o=>o.id===preferred)??list[0]
  setId(next?.id??'')
  if(!next||!roles.slice(0,2).includes(next.role))setView('Overview')
 }
 useEffect(()=>{api('/auth/session').then(async s=>{
  csrf=s.csrf;setUser(s);await refresh(sessionStorage.getItem('workspace')||'')
 }).catch(e=>{if(e.message==='Sign in again')setUser(null);else setError(e.message)})},[])
 useEffect(()=>{
  let active=true
  if(id)sessionStorage.setItem('workspace',id)
  setReady(false);setMembers([]);setEvents([])
  if(!org||!manage)return
  Promise.all([all(path+'/members'),all('/audit-events',id)]).then(([m,a])=>{
   if(active){setMembers(m.sort((a,b)=>a.display_name.localeCompare(b.display_name)))
    setEvents(a.sort((a,b)=>b.occurred_at.localeCompare(a.occurred_at)));setReady(true)}
  }).catch(e=>{if(active)setError(e.message)})
  return ()=>{active=false}
 },[org,view==='Audit log'])
 function open(name:string,member?:Member){setError('');setNotice('');setPerson(member);setModal(name);setMobile(false)}
 function go(name:string){setView(name);setMobile(false);setNotice('');setError('')}
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault();if(busy)return
  const data=Object.fromEntries(new FormData(e.currentTarget))
  setBusy(true);setError('')
  try{
   let next=id
   if(modal==='Create workspace'||modal==='Join workspace'){
    next=(await api(modal==='Create workspace'?'/organizations':'/invitations/accept',data)).organization_id
    go('Overview')
   }else if(modal==='Invite member'){
    await api(path+'/invitations',data);setNotice('Invitation sent. The code expires in 24 hours.')
   }else if(person){
    const [key,value]=String(data.change).split(':')
    await api(path+'/members/'+person.id,{[key]:value,expected_revision:person.revision},'PATCH')
    setNotice('Member access updated.')
   }
   setModal('');await refresh(next)
  }catch(e:any){setError(e.message==='Resource unavailable' && person?'Access unchanged. Keep at least one active owner.':e.message)}
  finally{setBusy(false)}
 }
 if(user===undefined)return <main className="p-10">{error||'Opening TrustOps…'}</main>
 if(!user)return <main className="login"><section><Brand/><Art/><small>WORKSPACE SECURITY</small><h1>One place to manage<br/>your team’s access.</h1></section>
  <article><div><div className="tile"><KeyRound/></div><h1>Welcome back</h1><p>Sign in with your organization’s identity provider to open your workspace.</p>
  <a className="primary" href="/api/v1/auth/login">Sign in with Keycloak <ArrowRight/></a>
  <p className="text-sm flex items-center gap-2"><ShieldCheck size={16}/>Multi-factor authentication required</p></div></article></main>
 const actions=<><button onClick={()=>open('Create workspace')}><Plus/>Create workspace</button>
 <button onClick={()=>open('Join workspace')}><KeyRound/>Join workspace</button></>
 const invite=<button className="primary" onClick={()=>open('Invite member')}><MailPlus/>Invite member</button>
 const team=<section className="card"><header><h2>Members</h2><span className="count">{members.length}</span>
 {view==='Overview'&&<button className="link ml-auto" onClick={()=>go('Members')}>View all <ArrowRight/></button>}</header>
 <div className="overflow-x-auto"><table><thead><tr><th>Member</th><th>Role</th><th>Status</th><th></th></tr></thead>
 <tbody>{members.slice(0,view==='Overview'?5:undefined).map(m=><tr key={m.id}><td><div className="flex items-center gap-3"><span className="avatar">{initials(m.display_name)}</span>{m.display_name}{m.id===org?.membership_id&&<small>You</small>}</div></td>
 <td>{title(m.role)}</td><td><span className={'pill '+m.state}>{title(m.state)}</span></td>
 <td>{(org?.role==='owner'||!roles.slice(0,2).includes(m.role))&&<button aria-label={'Manage '+m.display_name} onClick={()=>open('Manage access',m)}><Settings2/></button>}</td></tr>)}</tbody></table></div></section>
 return <div className="shell">
 <aside className={mobile?'shown':''}><Brand/><button aria-label="Close navigation" className="mobile" onClick={()=>setMobile(false)}><X/></button>
 {org&&<><label className="switch"><Building2/><select aria-label="Switch workspace" value={id} onChange={e=>{setMembers([]);setEvents([]);setReady(false);setId(e.target.value);go('Overview')}}>{orgs.map(o=><option key={o.id} value={o.id}>{o.name}</option>)}</select><ChevronDown/></label>
 <small>WORKSPACE</small>{['Overview','Evidence',...(manage?['Members','Audit log']:[])].map((item,i)=><button key={item} className={item===view?'selected':''} onClick={()=>go(item)}>{[<Layers3/>,<FileText/>,<Users/>,<ScrollText/>][i]}{item}</button>)}</>}
 <small>ORGANIZATIONS</small>{actions}
 <footer><span className="avatar">{initials(user.display_name)}</span><div className="truncate">{user.display_name}<p>{org?title(org.role):'Signed in'}</p></div>
 <button className="ml-auto" aria-label="Sign out" onClick={async()=>{try{await api('/auth/logout',{});sessionStorage.clear();location.reload()}catch(e:any){setError(e.message)}}}><LogOut/></button></footer></aside>
 <main><div className="bar"><button className="mobile" aria-label="Open navigation" onClick={()=>setMobile(true)}><PanelLeft/></button><Building2/>{org?.name||'TrustOps'} <span>/</span> {view}</div>
 <div className="content">
 {!modal&&error&&<p role="alert">{error}</p>}{notice&&<p role="status"><Check/>{notice}</p>}
 {!org?<section className="card empty"><div className="tile"><Layers3/></div><h1>Set up your workspace</h1><p>Create a workspace for your organization or join with an invitation code.</p><div className="flex gap-2 flex-wrap">{actions}</div></section>:view==='Evidence'?<Evidence key={id} org={org} members={members} csrf={csrf}/>:<>
 <header><div><h1>{view==='Overview'?'Workspace overview':view}</h1><p>{view==='Overview'?'Your organization and access at a glance.':view==='Members'?'Manage roles and workspace access.':'Workspace and evidence activity, newest first.'}</p></div>
 {manage&&view!=='Audit log'&&invite}</header>
 {view==='Overview'&&<section className="card profile"><div className="tile">{initials(org.name)}</div><div><h2>{org.name}</h2><p>/{org.slug}</p></div>
 <div><small>YOUR ROLE</small><b><ShieldCheck/>{title(org.role)}</b></div><div><small>TIME ZONE</small><b><Globe2/>{org.timezone}</b></div></section>}
 {manage&&(!ready?<p>Loading access…</p>:view==='Audit log'?<AuditLog events={events} members={members}/>:team)}
 </>}</div></main>
 {modal&&<div className="overlay"><form role="dialog" aria-label={modal} onSubmit={submit}><header><h2>{modal}</h2><button disabled={busy} type="button" aria-label="Close" onClick={()=>{setModal('');setError('')}}><X/></button></header>
 {modal==='Create workspace'?<><label>Organization name<input autoFocus name="name" maxLength={100} required/></label><label>Workspace slug<input name="slug" required pattern="[a-z0-9\-]{1,64}" placeholder="acme-security"/></label><label>Time zone<input required name="timezone" defaultValue={Intl.DateTimeFormat().resolvedOptions().timeZone}/></label></>:
 modal==='Join workspace'?<label>Invitation code<input autoFocus required name="token" autoComplete="off"/></label>:
 modal==='Invite member'?<><label>Email address<input autoFocus required type="email" name="email"/></label><label>Workspace role<select name="role" defaultValue="viewer">{roles.slice(org?.role==='owner'?0:2).map(r=><option key={r} value={r}>{title(r)}</option>)}</select></label><p>Codes expire in 24 hours. Sending a new one replaces the previous code.</p></>:
 <><p>{person?.display_name} · {title(person!.role)}</p><label>Change access<select required defaultValue="" name="change"><option value="" disabled>Select an action</option>{roles.slice(org?.role==='owner'?0:2).filter(r=>r!==person?.role).map(r=><option key={r} value={'role:'+r}>Change to {title(r)}</option>)}{['active','suspended','removed'].filter(s=>s!==person?.state).map(s=><option key={s} value={'status:'+s}>{s==='active'?'Restore access':s==='removed'?'Remove member':'Suspend access'}</option>)}</select></label></>}
 {error&&<p role="alert">{error}</p>}<button disabled={busy} className="primary">{busy?'Saving…':modal==='Manage access'?'Save changes':modal==='Invite member'?'Send invitation':modal}<ArrowRight/></button>
 </form></div>}</div>
}
createRoot(document.getElementById('root')!).render(<App/>)
