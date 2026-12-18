const historyTurns=[], topics=new Set();
const el = id => document.getElementById(id);
const logBox = el('log'), input = el('msg'), form = el('request');
function line(text,user=false){
  const item=document.createElement('article');
  item.textContent=text;
  if(user) item.className='you';
  logBox.append(item);
  logBox.scrollTop=logBox.scrollHeight;
}
async function post(path,body){
  const response=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  if(!response.ok) throw Error(String(response.status));
  return response.json();
}
function start(){
  window.speechSynthesis?.cancel();
  logBox.replaceChildren(); historyTurns.length=0; topics.clear();
  line('Hi! I can help you explore Northline, a sample sales platform. What would you like to know about pricing, lead routing or CRM setup?');
  el('mode').textContent='Sample data';
}
start();
el('reset').onclick=start;
el('audio').disabled=!window.speechSynthesis;
el('audio').onchange=()=>window.speechSynthesis.cancel();
el('chat').onsubmit=async event=>{
  event.preventDefault();
  const message=input.value.trim();
  if(!message || el('send').disabled) return;
  line(message,true);
  input.value='';
  el('send').disabled=el('reset').disabled=true;
  el('mode').textContent='Checking…';
  try{
    const data=await post('chat',{message,history:historyTurns.slice(-4)});
    historyTurns.push(message); followTopic(message);
    line(data.answer);
    el('mode').textContent=data.mode==='model'?'AI reply':'Local reply';
    if(el('audio').checked) speak(data.answer);
  }catch{
    line('Could not reach the assistant. Please try again.');
    el('mode').textContent='Offline';
  }finally{el('send').disabled=el('reset').disabled=false;}
};
document.querySelectorAll('.chips button').forEach(b=>b.onclick=()=>{
  if(!el('send').disabled){input.value=b.textContent;el('chat').requestSubmit();}
});
const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
if(Speech){
  const mic=el('mic');
  mic.hidden=false;
  mic.onclick=()=>{
    if(!confirm('Your browser may send audio to its speech service. Continue with sample data only?'))return;
    const session=new Speech();
    session.lang='en-US';
    session.onresult=e=>{input.value=e.results[0][0].transcript.slice(0,600);};
    session.onerror=()=>line('Dictation unavailable. Type your question instead.');
    session.onend=()=>{mic.disabled=false;mic.textContent='Dictate';};
    session.start();mic.disabled=true;mic.textContent='Listening';
  };
}
form.onsubmit=async event=>{
  event.preventDefault();
  const payload=Object.fromEntries(new FormData(form));
  payload.topics=[...topics]; payload.consent=form.elements.consent.checked;
  const button=form.querySelector('button');
  button.disabled=true;
  try{
    const data=await post('requests',payload);
    el('result').textContent='Local slot reserved for the '+data.route+' team. No calendar invitation sent.';
    el('handoff').hidden=false; el('summary').textContent=data.summary; el('draft').textContent=data.followup;
    form.reset();
  }catch(error){el('result').textContent=error.message==='409'?'That time was taken. Choose another.':'Could not save. Check your information and try again.';}
  finally{await loadSlots();}
};

let cards={}, slide=0, order=[], stream;
const focus=form.elements.need;
function speak(text){
  window.speechSynthesis?.cancel();
  window.speechSynthesis?.speak(new SpeechSynthesisUtterance(text));
}
function showSlide(n){
  if(!order.length)return;
  window.speechSynthesis?.cancel();
  slide=(n+order.length)%order.length;
  const key=order[slide], [title,copy,question]=cards[key];
  el('index').textContent='NORTHLINE   /   '+(slide+1)+' OF '+order.length;
  el('title').textContent=title;
  el('copy').textContent=copy;
  el('question').textContent=question;
  topics.add(key);
}
function personalize(key){
  if(!cards[key])return;
  order=[key,...Object.keys(cards).filter(k=>k!==key)];
  showSlide(0);
}
function followTopic(text){
  const match=[[/hubspot|salesforce|crm|sync|integration/i,'CRM sync'],
    [/security|sso|encryption|privacy/i,'Security'],[/rout|territory/i,'Lead routing'],
    [/cost|pric|plan|much/i,'Pricing']].find(([pattern])=>pattern.test(text));
  if(match)personalize(match[1]);
}
focus.onchange=()=>personalize(focus.value);
el('prev').onclick=()=>showSlide(slide-1);
el('next').onclick=()=>showSlide(slide+1);
el('read').disabled=!window.speechSynthesis;
el('read').onclick=()=>speak(el('title').textContent+'. '+el('copy').textContent);
function stopCamera(){
  stream?.getTracks().forEach(track=>track.stop());
  stream=null;el('video').srcObject=null;el('video').hidden=true;
  el('camera').textContent='Camera preview';
}
el('camera').onclick=async()=>{
  if(stream)return stopCamera();
  try{
    stream=await navigator.mediaDevices.getUserMedia({video:true,audio:false});
    el('video').srcObject=stream;el('video').hidden=false;
    el('camera').textContent='Stop camera';
  }catch{line('Camera unavailable. You can continue without video.');}
};
window.addEventListener('pagehide',stopCamera);
el('reset').onclick=()=>{
  stopCamera();start();form.reset();input.value='';el('handoff').hidden=true;
  el('summary').textContent=el('draft').textContent=el('result').textContent='';
  personalize('General tour');loadSlots();
};
async function loadSlots(){
  const select=form.elements.time, submit=form.querySelector('button');
  submit.disabled=true;select.replaceChildren(new Option('Choose a time',''));
  try{
    const response=await fetch('/api/slots');
    if(!response.ok)throw Error();
    const slots=await response.json();
    slots.forEach(value=>select.add(new Option(new Date(value).toLocaleString([],{
      weekday:'short',month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'}),value)));
    submit.disabled=!slots.length;
    if(!slots.length)select.options[0].textContent='No slots available';
  }catch{select.options[0].textContent='Reload to retry';}
}
fetch('/api/cards').then(r=>r.json()).then(data=>{
  cards=data;personalize(focus.value);
}).catch(()=>{el('deck').hidden=true;});
loadSlots();
