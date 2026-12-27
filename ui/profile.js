let listener,currentCall
const statusText=text=>el('proof').textContent=text
function loginAs(data){
 sessionStorage.sarvamDemoToken=data.token
 sessionStorage.sarvamDemoRole=data.role
 sessionStorage.sarvamDemoUser=data.username
 location.reload()
}
const loginForm=el('login')
const submitLogin=el('loginSubmit'), otp=el('otp'), resend=el('resendCode')
let challenge=null,codeTimer,loginBusy=false
function loginMode(){
 const signup=el('join').checked
 el('signup').hidden=!signup
 loginForm.elements.name.required=loginForm.elements.address.required=signup
 el('loginHeading').textContent=signup?'Create your account':'Sign in by phone'
 submitLogin.textContent=signup?'Create account and sign in':'Send sign-in code'
}
el('join').onchange=loginMode
loginForm.elements.role.onchange=()=>{el('skill').hidden=loginForm.elements.role.value!=='provider'}
function tickCode(){
 const seconds=Math.max(0,Math.ceil((challenge.expires-Date.now())/1000))
 const wait=Math.max(0,Math.ceil((challenge.resend-Date.now())/1000))
 el('otpTime').textContent=seconds?'Code expires in '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0'):'Code expired. Request another code.'
 submitLogin.disabled=loginBusy||!seconds
 resend.disabled=loginBusy||wait>0
 resend.textContent=wait?'Resend in '+wait+'s':'Resend code'
}
el('editPhone').onclick=()=>{
 clearInterval(codeTimer)
 challenge=null
 el('loginError').textContent=''
 el('phoneFields').hidden=false
 el('otpFields').hidden=el('otpActions').hidden=true
 otp.disabled=true
 otp.value=''
 submitLogin.disabled=false
 loginMode()
 loginForm.elements.username.focus()
}
async function submitPhone(retry){
 if(loginBusy)return
 loginBusy=true
 el('loginError').textContent=''
 submitLogin.disabled=resend.disabled=el('editPhone').disabled=true
 try{
  if(challenge&&!retry){
   const data=await api('/account/verify',{ticket:challenge.ticket,code:otp.value})
   return loginAs(data)
  }
  const data=challenge?.request||{phone:loginForm.elements.username.value.trim()}
  if(!retry&&el('join').checked)Object.assign(data,{role:loginForm.elements.role.value,name:loginForm.elements.name.value,address:loginForm.elements.address.value,service:loginForm.elements.specialty.value})
  const result=await api('/account/code',data)
  challenge={ticket:result.ticket,request:data,expires:Date.now()+1000*result.expires_in,resend:Date.now()+1000*result.resend_after}
  el('phoneFields').hidden=true
  el('otpFields').hidden=el('otpActions').hidden=false
  el('loginHeading').textContent='Check your texts'
  el('sentTo').textContent='Enter the code sent to '+data.phone+'.'
  otp.disabled=false
  otp.required=true
  otp.value=''
  submitLogin.textContent='Verify and sign in'
  otp.focus()
  clearInterval(codeTimer)
  codeTimer=setInterval(tickCode,1000)
 }catch(err){
  el('loginError').textContent=err.message
  if(challenge)otp.select()
 }finally{
  loginBusy=false
  el('editPhone').disabled=submitLogin.disabled=false
  if(challenge)tickCode()
 }
}
resend.onclick=()=>submitPhone(true)
loginForm.onsubmit=e=>{e.preventDefault();submitPhone(false)}
function reviewJob(id){
 filter='All';render()
 const job=jobs.find(j=>j.id===id)
 el('job-'+id)?.scrollIntoView({behavior:'smooth',block:'center'})
 if(job&&['Assigned','On hold'].includes(job.status))save('/'+id,{action:'answer'})
}
async function refreshProfile(){
 me=await api('/account/me')
 el('identity').replaceChildren()
 for(const label of [me.name,me.role==='provider'?'Service provider':'Customer',me.phone,me.address,me.service].filter(Boolean)){
  const p=document.createElement('p');p.textContent=label;el('identity').append(p)
 }
 el('listen').checked=me.receive
 el('prefNote').textContent=me.phone?'Allow automated job and price updates on this phone.':'Keep this tab open for calls about your jobs. Calls connect automatically.'
 el('prefStatus').textContent=!me.receive?'Updates will appear on the dashboard.':me.phone||listener?.state==='registered'?'Incoming calls enabled.':me.voiceReady?'Connecting incoming calls…':'Voice offline. Updates will appear on the dashboard.'
 render()
}
function profileView(){
 showPanel('profile')
 refreshProfile().catch(e=>el('prefStatus').textContent=e.message)
}

const callLang=el('callLang'), speak=el('speak')
fetch('/api/config').then(r=>r.json()).then(({languages})=>{
 for(const [code,name] of Object.entries(languages))callLang.add(new Option(name,code,false,code===(localStorage.sarvamCallLang||'hi')))
})
callLang.onchange=()=>localStorage.sarvamCallLang=callLang.value
let recording,playback
function finishCall(socket){
 if(currentCall!==socket)return
 currentCall=null
 playback?.pause()
 if(recording?.state==='recording')recording.stop()
 el('hangup').disabled=speak.disabled=true
 el('launch').disabled=false
 callLang.disabled=false
 statusText('Call ended.')
 load()
}
function openAudio(listen){
 const socket=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/browser-audio')
 socket.onopen=()=>socket.send(JSON.stringify({token:sessionStorage.sarvamDemoToken,code:sessionStorage.sarvamDemoCode,lang:callLang.value||'hi',listen}))
 socket.onmessage=e=>{
  const m=JSON.parse(e.data)
  if(m.ping)return
  if(m.ready){socket.state='registered';return}
  if(m.ended){if(!socket.finalAudio)finishCall(socket);return}
  if(currentCall&&currentCall!==socket){socket.send('{"end":true}');return}
  currentCall=socket
  socket.finalAudio=m.done
  if(!el('phone').open)showPanel('phone')
  statusText(m.text)
  el('hangup').disabled=false
  el('launch').disabled=false
  callLang.disabled=true
  playback=new Audio('data:audio/wav;base64,'+m.audio)
  const ready=()=>{
   if(currentCall!==socket)return
   if(m.done){socket.finalAudio=false;finishCall(socket)}
   else speak.disabled=false
  }
  playback.onended=ready
  playback.play().catch(ready)
 }
 socket.onclose=()=>{
  if(listener===socket){listener=null;el('prefStatus').textContent='Browser calls offline.'}
  if(socket.finalAudio)return
  const unexpected=currentCall===socket
  finishCall(socket)
  if(unexpected)statusText('Call disconnected. Check your dashboard before retrying.')
 }
 return socket
}
async function startPhone(){
 showPanel('phone')
 if(currentCall)return
 statusText('Connecting to KaamCall…')
 el('launch').disabled=true
 try{
  const stream=await navigator.mediaDevices.getUserMedia({audio:true})
  stream.getTracks().forEach(t=>t.stop())
 }catch(e){statusText(e.message);el('launch').disabled=false;return}
 currentCall=openAudio(false)
 el('hangup').disabled=false
}
speak.onclick=async()=>{
 if(recording?.state==='recording'){recording.stop();return}
 const socket=currentCall
 speak.disabled=true
 try{
  const stream=await navigator.mediaDevices.getUserMedia({audio:true})
  if(currentCall!==socket){stream.getTracks().forEach(t=>t.stop());return}
  const rec=recording=new MediaRecorder(stream), chunks=[]
  rec.ondataavailable=e=>chunks.push(e.data)
  rec.onstop=async()=>{
   clearTimeout(timer)
   stream.getTracks().forEach(t=>t.stop())
   speak.textContent='Speak'
   if(currentCall!==socket)return
   speak.disabled=true
   statusText('Listening to your reply…')
   const reader=new FileReader()
   reader.onload=()=>{if(currentCall===socket)socket.send(JSON.stringify({mime:rec.mimeType,data:reader.result.split(',')[1]}))}
   reader.readAsDataURL(new Blob(chunks))
  }
  rec.start()
  const timer=setTimeout(()=>{if(rec.state==='recording')rec.stop()},27500)
  speak.textContent='Send reply'
 }catch(e){statusText(e.message)}
 speak.disabled=false
}
el('hangup').onclick=()=>{
 const s=currentCall
 if(!s)return
 if(s===listener)s.send('{"end":true}')
 else s.close()
 finishCall(s)
}
el('listen').onchange=async e=>{
 const box=e.target
 box.disabled=true
 try{
  await api('/account/calls',{enabled:box.checked})
  if(!me.phone){
   listener?.close()
   listener=box.checked?openAudio(true):null
  }
  await refreshProfile()
 }catch(err){box.checked=!box.checked;el('prefStatus').textContent=err.message}
 finally{box.disabled=false}
}
if(sessionStorage.sarvamDemoToken)refreshProfile().then(()=>{
 if(!me.phone&&me.receive&&me.voiceReady)listener=openAudio(true)
}).catch(e=>el('prefStatus').textContent=e.message)
