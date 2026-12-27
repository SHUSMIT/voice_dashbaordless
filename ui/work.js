const period=el('period')
period.value=new Date().toISOString().slice(0,7)
period.onchange=earnings
function earnings(){
 const month=period.value||new Date().toISOString().slice(0,7)
 const completed=jobs.filter(j=>j.status==='Completed'&&j.completed_at)
 const sum=prefix=>'₹'+completed.filter(j=>j.completed_at.startsWith(prefix)).reduce((s,j)=>s+j.pay,0).toLocaleString('en-IN')
 el('monthly').textContent=sum(month)
 el('yearly').textContent=sum(month.slice(0,4))
 el('monthLabel').textContent=new Date(month+'-01T12:00Z').toLocaleString('en-IN',{month:'long',year:'numeric',timeZone:'UTC'})
 el('yearLabel').textContent=month.slice(0,4)+' total'
}
let services={}
const catalogReady=fetch('/api/config').then(r=>r.json()).then(config=>{
 services=config.services
 const select=el('bookForm').elements.service
 select.add(new Option('Select a service',''))
 for(const name of Object.keys(services)){select.add(new Option(name,name));loginForm.elements.specialty.add(new Option(name,name))}
})
async function browse(){
 showPanel('catalog')
 el('searchServices').value=''
 await catalogReady
 showChoices()
}
function showChoices(){
 const q=el('searchServices').value.trim().toLowerCase()
 const icons=['wrench','audio-lines','hammer','paint-roller','spray-can','briefcase-business','map-pin','hammer','clock-3','user-round']
 el('choices').replaceChildren()
 Object.entries(services).forEach(([name,description],i)=>{
  if(!(name+' '+description).toLowerCase().includes(q))return
  const b=document.createElement('button')
  b.innerHTML=tile(icons[i],['peach','lilac','blue','gold'][i%4])+'<div>'+esc(name)+'<small>'+esc(description)+'</small></div>'+icon('chevron-right')
  b.onclick=()=>book({service:name})
  el('choices').append(b)
 })
 if(!el('choices').childElementCount)el('choices').textContent='No match. Try General help.'
}
el('searchServices').oninput=showChoices
const form=el('bookForm')
async function book(draft){
 await catalogReady
 form.reset()
 delete form.dataset.requestKey
 delete form.dataset.submission
 for(const field of ['service','title','area','scheduled','pay'])form.elements[field].value=draft[field]??''
 el('bookError').textContent=''
 el('catalog').close()
 showPanel('booking')
}
form.onsubmit=async e=>{
 e.preventDefault()
 const data=Object.fromEntries(new FormData(form))
 data.pay=Number(data.pay)
 const submit=form.querySelector('button')
 if(submit.disabled)return
 const submission=JSON.stringify(data)
 if(form.dataset.submission!==submission){
  form.dataset.requestKey=crypto.randomUUID()
  form.dataset.submission=submission
 }
 submit.disabled=true
 try{
  await api('',data,form.dataset.requestKey)
  el('booking').close()
  if(!el('helper').hidden){clearProposal();bubble('Request sent. You can track it under My requests.');messages=[];await saveChat()}
  homeView();await load()
 }catch(e){el('bookError').textContent=e.message}
 finally{submit.disabled=false}
}
let messages=[],mic=null
const chat=el('chat'),question=el('question')
let threads=[],current=null,loaded=false
const chatKey='sarvam-chat-'+username
function bubble(text,mine=false,remember=true){
 if(!mine)text=text.replace(' No jobs are on hold.', '\n\nNo jobs are on hold.')
 if(remember&&current)current.lines.push([mine,text])
 const p=document.createElement('p')
 for(const part of text.split(/(\*\*[^*]+\*\*)/g)){
  if(!mine&&part.startsWith('**')&&part.endsWith('**')){
   const title=document.createElement('strong');title.textContent=part.slice(2,-2);p.append(title)
  }else p.append(document.createTextNode(part))
 }
 p.className=mine?'mine':'reply'
 chat.append(p);chat.scrollTop=chat.scrollHeight
 requestAnimationFrame(()=>{chat.scrollTop=chat.scrollHeight})
}
function listChats(){
 el('chatList').replaceChildren()
 el('chatSelect').replaceChildren()
 for(const thread of threads){
  const name=thread.lines[0]?.[1]||'New chat'
  const b=document.createElement('button')
  b.textContent=name;b.title=name;b.classList.toggle('selected',thread===current)
  b.onclick=()=>openChat(thread)
  el('chatList').append(b)
  el('chatSelect').add(new Option(name,thread.id,false,thread===current))
 }
 el('deleteChat').hidden=!current?.lines.length
}
async function saveChat(){
 const thread=current
 if(!thread?.lines.length)return
 localStorage.setItem(chatKey,thread.id)
 threads=[thread,...threads.filter(t=>t!==thread)]
 listChats()
 try{await api('/assistant/chats',thread)}
 catch(e){bubble('Chat could not be saved. '+e.message,false,false)}
}
function openChat(thread){
 if(!loaded||el('sendAI').disabled||mic)return
 if(!thread)thread=threads.find(t=>!t.lines.length)
 current=thread||{id:crypto.randomUUID(),lines:[]}
 if(!threads.includes(current))threads.unshift(current)
 localStorage.setItem(chatKey,current.lines.length?current.id:'new')
 chat.replaceChildren();question.value='';hint.textContent=''
 messages=[]
 for(const [mine,text] of current.lines){
  bubble(text,mine,false)
  if(mine||messages.length%2)messages.push(text)
 }
 if(messages.length%2)messages.pop()
 if(!current.lines.length){
  const h=document.createElement('h1');h.textContent='How can I help, '+nameOf(username)+'?';chat.append(h)
  bubble(role==='customer'?'Describe the work, location, time and budget. I can draft a request, explain services or help with an existing booking.':'Ask about open jobs, earnings or bookings. I can help you respond to offers and update your work.',false,false)
  const examples=role==='customer'?['What services can I book?','Show my current requests']:['Which jobs are available?','What did I earn this month?']
  for(const text of examples){
   const b=document.createElement('button')
   b.textContent=text;b.onclick=()=>{question.value=text;question.focus()};chat.append(b)
  }
 }
 listChats()
 chat.scrollTop=current.lines.length?chat.scrollHeight:0
}
function assistant(){location.hash='assistant'}
async function chatRoute(){
 if(!username||!sessionStorage.sarvamDemoToken)return
 const active=location.hash==='#assistant'
 el('dashboard').hidden=active
 el('helper').hidden=!active
 const nav=el('navigation').children
 nav[0].classList.toggle('selected',!active)
 nav[1].classList.toggle('selected',active)
 if(!active){if(mic){mic.discard=true;mic.stop()}return}
 if(!loaded){
  question.disabled=true
  hint.textContent='Loading conversation…'
  try{
   threads=await api('/assistant/chats')
   loaded=true
   const last=localStorage.getItem(chatKey)
   openChat(last==='new'?null:threads.find(t=>t.id===last)||threads[0])
  }catch(e){
   loaded=true
   openChat()
   hint.textContent='Starting a new chat. Previous chats could not be loaded.'
  }finally{
   question.disabled=false
   if(!el('helper').hidden)question.focus()
  }
 }
 chat.scrollTop=current?.lines.length?chat.scrollHeight:0
}
el('newChat').onclick=()=>openChat()
el('chatSelect').onchange=e=>openChat(threads.find(t=>t.id===e.target.value))
el('deleteChat').onclick=async()=>{
 if(el('sendAI').disabled||mic||!current||!confirm('Delete this conversation?'))return
 const item=current
 try{
  await api('/assistant/chats',{id:item.id,lines:[],remove:true})
  threads=threads.filter(t=>t!==item);openChat(threads[0])
 }catch(e){hint.textContent=e.message}
}
question.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();el('compose').requestSubmit()}}
function clearProposal(){chat.querySelectorAll('.proposal').forEach(x=>x.remove())}
function proposal(label,action){
 const b=document.createElement('button')
 b.className='primary proposal';b.textContent=label;b.onclick=action;chat.append(b)
 chat.scrollTop=chat.scrollHeight
}
el('compose').onsubmit=async e=>{
 e.preventDefault()
 const text=question.value.trim()
 if(!text||!current||el('sendAI').disabled)return
 mic?.stop()
 clearProposal()
 bubble(text,true)
 question.value=''
 const turns=[...messages,text].slice(-7)
 el('sendAI').disabled=true
 el('aiHint').textContent='Thinking…'
 try{
  const result=await api('/assistant/ask',{messages:turns,dialogue:true,month:period.value||new Date().toISOString().slice(0,7)})
  const reply=result.answer||'Review these details before continuing.'
  messages=[...turns,reply]
  bubble(reply)
  if(result.draft)proposal('Review request',()=>book(result.draft))
  if(result.proposal){
   const j=result.job,a=result.proposal
   const label={accept:'Accept offer',decline:'Reject offer',counter:'Offer ₹'+a.amount,start:'Start work',finish:'Finish work',cancel:'Cancel request',hold:'Report unfinished work',confirm:'Confirm completion',rate:'Rate '+a.rating+' / 5'}[a.action]
   bubble((j.provider_name?j.provider_name+' · ':'')+details({...j,pay:JSON.parse(j.bids||'[]').at(-1)||j.pay}))
   if(a.action==='counter' && role==='customer')bubble('This will book the lowest available offer within your budget, or send your price to eligible bidders.')
   proposal(label,async event=>{
    event.target.disabled=true
    try{
     const updated=await api('/'+j.id,a)
     bubble(updated.title+' · '+updated.status+(updated.status==='Assigned'?' - '+updated.provider_name+' ₹'+updated.pay:'')+(a.action==='rate'?' · '+a.rating+'/5':''))
     messages=[];clearProposal();await saveChat();await load()
    }catch(err){bubble(err.message);clearProposal()}
   })
  }
 }catch(err){bubble(err.message)}
 finally{await saveChat();el('sendAI').disabled=false;el('aiHint').textContent=''}
}
const dictate=el('dictate')
const hint=el('aiHint')

dictate.onclick=async()=>{
 if(mic){mic.stop();return}
 let stream
 try{
  dictate.disabled=true
  stream=await navigator.mediaDevices.getUserMedia({audio:true})
  if(el('helper').hidden){stream.getTracks().forEach(t=>t.stop());dictate.disabled=false;return}
  const rec=mic=new MediaRecorder(stream)
  const chunks=[]
  rec.ondataavailable=e=>chunks.push(e.data)
  rec.onstop=async()=>{
   clearTimeout(timer)
   stream.getTracks().forEach(t=>t.stop())
   mic=null
   dictate.disabled=true
   dictate.innerHTML=icon('mic')+'Dictate'
   try{
    if(rec.discard)return
    hint.textContent='Transcribing…'
    const r=await fetch('/api/demo/assistant/dictate',{method:'POST',
     headers:{'X-KaamCall-Session':sessionStorage.sarvamDemoToken,'x-passcode':sessionStorage.sarvamDemoCode||''},
     body:new Blob(chunks,{type:rec.mimeType||chunks[0].type})})
    const data=await r.json()
    if(!r.ok)throw Error(data.detail)
    question.value=(question.value+' '+data.text).trim().slice(0,700)
    hint.textContent='Review your message before sending.'
    question.focus()
   }catch(e){hint.textContent=e.message}
   finally{dictate.disabled=false;el('sendAI').disabled=false}
  }
  rec.start()
  const timer=setTimeout(()=>{if(rec.state==='recording')rec.stop()},28000)
  dictate.disabled=false
  dictate.textContent='Stop listening'
  el('sendAI').disabled=true
  hint.textContent='Listening…'
 }catch{
  stream?.getTracks().forEach(t=>t.stop())
  mic=null;dictate.disabled=false
  hint.textContent='Check your microphone permission or type your message.'
 }
}
window.addEventListener('hashchange',chatRoute)
window.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!el('helper').hidden&&!document.querySelector('dialog[open]'))homeView()
})
chatRoute()
new ResizeObserver(()=>{if(!el('helper').hidden&&current?.lines.length)chat.scrollTop=chat.scrollHeight}).observe(chat)
if(username&&role&&sessionStorage.sarvamDemoToken){
 load()
 let polling=false
 setInterval(async()=>{
  if(busy||polling)return
  polling=true
  try{await load()}finally{polling=false}
 },1000)
}

const scanJob=el('scanJob'), jobCard=el('jobCard')
scanJob.onclick=()=>jobCard.click()
jobCard.onchange=async()=>{
 const file=jobCard.files[0]
 jobCard.value=''
 if(!file)return
 if(file.size>2000000){hint.textContent='Choose a file under 2 MB.';return}
 if(!confirm('Send this job card to Sarvam Document AI? Review the extracted details before sending your request.'))return
 const original=question.value
 scanJob.disabled=true
 hint.textContent='Reading job details…'
 try{
  const response=await fetch('/api/demo/assistant/job-card',{method:'POST',body:file,
    headers:{'X-KaamCall-Session':sessionStorage.sarvamDemoToken,'x-passcode':sessionStorage.sarvamDemoCode||''}})
  const result=await response.json()
  if(!response.ok)throw Error(result.detail)
  if(question.value!==original||original.length+result.text.length+1>700){
   hint.textContent=result.text
   return
  }
  question.value=(original+'\n'+result.text).trim()
  hint.textContent='Check the date, location and budget before sending.'
  question.focus()
 }catch(e){hint.textContent=e.message}
 finally{scanJob.disabled=false}
}
