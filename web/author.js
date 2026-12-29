'use strict';
const $=id=>document.getElementById(id), T=(id,s)=>{$(id).textContent=s};
const actors=window.CATALOG.actors, byVoice=k=>actors.find(v=>v.voiceId===k);
const engine=document.querySelector('meta[name=engine]').content;
const armed=!!engine&&engine!=='OFFLINE_TOKEN'&&location.protocol==='http:';
const limit=3000000;
const id=()=>crypto.randomUUID(), role=name=>({id:id(),name,voice:'',brief:'',notes:'',revision:null,recipe:null,description:'',appearance:'',direction:'',changes:[]});
const fresh=()=>({format:'voice-lab/book-2',id:id(),title:'Untitled book',text:'',roles:[role('Narrator')],passages:[],auditions:[]});
let book=fresh(),active=book.roles[0],dirty=false,pending=null,page=0,waiting=false;
function warn(s){T('error',s);$('error').hidden=!s;}
function store(){dirty=true;T('state','Unsaved changes · Save book to keep them');}
function clean(){dirty=false;T('state','Local project · '+book.roles.filter(r=>!r.voice||r.voice==='brief').length+' roles still open');}
function saveData(name,data,asText=false){
 const blob=new Blob([asText?data:JSON.stringify(data,null,2)],{type:asText?'text/plain;charset=utf-8':'application/json'});
 const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),15000);
}
function textParts(t){return t.split(/\n[ \t]*\n+/).map(v=>v.trim()).filter(Boolean);}
function sync(){
 const text=$('manuscript').value;
 if(book.text===text)return;
 const prev=new Map(),counts=new Map(),ne=textParts(text);
 for(const p of book.passages)prev.set(p.text,prev.has(p.text)?null:p);
 for(const t of ne)counts.set(t,(counts.get(t)||0)+1);
 const before=book.passages,focus=before[cursor]?.id;
 const unchanged=before.length===ne.length&&before.every((p,j)=>p.text===ne[j]);
 book.text=text;
 book.passages=ne.map((t,i)=>{
  if(counts.get(t)===1&&prev.get(t))return prev.get(t);
  if(unchanged)return before[i];
  return {text:t,id:id(),role:''};
 });
 const here=book.passages.findIndex(p=>p.id===focus);
 cursor=here<0?Math.min(cursor,Math.max(0,ne.length-1)):here;
 closeChange();showPassages();
}
const opt=(s,v,t)=>s.add(new Option(t,v));
function showPassages(){
 T('count',(book.text.trim()?book.text.trim().split(/\s+/).length:0)+' words · '+book.passages.length+' passages');
 const n=Math.max(1,Math.ceil(book.passages.length/12));page=Math.min(Math.max(0,page),n-1);
 $('passages').replaceChildren();
 book.passages.slice(page*12,page*12+12).forEach((p,j)=>{
  const row=document.createElement('div'),label=document.createElement('span'),box=document.createElement('select');
  label.textContent=(page*12+j+1)+'. '+p.text;row.className='part';opt(box,'','Unassigned');
  for(const r of book.roles)opt(box,r.id,r.name);
  box.value=p.role;box.onchange=()=>{p.role=box.value;store();arc();};
  box.setAttribute('aria-label','Speaker for line '+(page*12+j+1));
  const look=document.createElement('button');look.className='link';look.textContent='View at line '+(page*12+j+1);
  look.onclick=()=>go(page*12+j);
  row.append(label,box,look);$('passages').append(row);
 });
 $('previous').disabled=!page;$('next').disabled=page+1===n;
 T('page',(page+1)+' / '+n);arc();
}
function roleMenu(){
 $('role').replaceChildren();
 for(const r of book.roles)opt($('role'),r.id,r.name);
 $('role').value=active.id;
}
function selectVoice(k){
 const v=byVoice(k);
 active.voice=k;active.revision=v?.revision??null;active.recipe=v?.recipe??null;store();render();
}
function fillVoices(){
 const sel=$('actor');sel.replaceChildren();
 opt(sel,'','Leave uncast');opt(sel,'brief','Describe a new voice…');
 for(const a of actors)opt(sel,a.voiceId,a.id+' · '+(a.status==='saved'?'Studio':'Candidate'));
 for(const v of book.auditions)opt(sel,v.sha256,'My audition · '+v.brief.slice(0,34));
 sel.value=active.voice;
}
function render(){
 for(const a of document.querySelectorAll('audio'))a.pause();
 pending=null;T('message','');$('voiceResult').hidden=true;
 roleMenu();fillVoices();closeChange();
 for(const field of fields)$(field).value=active[field];arc();
 const el=$('actorInfo');el.replaceChildren();$('brief').value=active.brief;$('notes').value=active.notes;
 const v=byVoice(active.voice),original=book.auditions.find(a=>a.sha256===active.voice);
 $('design').hidden=active.voice!=='brief';
 const add=(kind,s,c='')=>{const node=document.createElement(kind);node.className=c;node.textContent=s;el.append(node);return node;};
 if(!active.voice){add('strong','Uncast');add('p','Keep writing. The role and its passages will be here when you choose a voice.');}
 else if(v){
  add('strong',v.id+' · '+v.role,'small');add('p',v.brief);add('span','Intended sound · confirm by listening','dim');
  const sample=add('audio','');sample.controls=true;sample.hidden=true;
  function preview(f,label){if(!f)return;const b=add('button',label,'wide');b.onclick=()=>{sample.src=f;sample.hidden=false;sample.play().catch(()=>warn('Could not open this recording.'));};}
  preview(v.part,'Hear in character');preview(v.sample,'Hear common line');
  if(!v.part&&!v.sample)add('p','This checkout has descriptions only. Listening clips are separate.','dim');
  if(active.revision!==v.revision||active.recipe!==v.recipe)add('p','This catalog differs from the saved reference. Reconfirm the voice before recording.','warning');
 }else if(original){
  add('strong','Original audition');add('p',original.brief);
  const a=add('audio','');a.controls=true;a.src='data:audio/wav;base64,'+original.wav;
  const b=add('button','Save voice','wide');b.onclick=()=>saveVoice(original);
 }else add('p','Save the brief with this role. Audition it before deciding.');
}
function show(){
 $('title').value=book.title;$('manuscript').value=book.text;
 active=book.roles[0];page=0;cursor=0;showPassages();render();
}
let timer;
$('manuscript').oninput=()=>{store();clearTimeout(timer);timer=setTimeout(sync,300);};
$('manuscript').onblur=()=>{clearTimeout(timer);sync();};
$('title').oninput=e=>{book.title=e.target.value;store();};
$('previous').onclick=()=>{page--;showPassages();};
$('next').onclick=()=>{page++;showPassages();};
$('add').onclick=()=>{
 const name=$('newRole').value.trim();
 if(!name||book.roles.some(r=>r.name.toLowerCase()===name.toLowerCase()))return warn('Choose a unique name for this role.');
 active=role(name);book.roles.push(active);$('newRole').value='';store();render();showPassages();warn('');
};
$('role').onchange=e=>{active=book.roles.find(v=>v.id===e.target.value);render();};
$('actor').onchange=e=>selectVoice(e.target.value);
$('brief').oninput=e=>{active.brief=e.target.value;pending=null;$('custom').pause();$('voiceResult').hidden=true;store();};
$('notes').oninput=e=>{active.notes=e.target.value;store();};
$('save').onclick=()=>{sync();saveData('manuscript.voice-lab.json',book);clean();T('state','Download requested · Check your saved file');};
$('exportText').onclick=()=>saveData('manuscript.txt',$('manuscript').value,true);
$('sample').onclick=()=>{
 if((dirty||book.text)&&!confirm('Start the example instead? Save first if you need your current draft.'))return;
 book=fresh();book.title='The hidden door';book.roles.push(role('Mara'),role('Leo'));show();
 $('manuscript').value='At dusk, a line of gold appeared on the library wall.\n\n“Do you see a door?” Mara asked.\n\n“No,” said Leo. “I see a way home.”';
 sync();book.passages.forEach((p,i)=>p.role=book.roles[i].id);
 Object.assign(book.roles[1],{description:'Mara is a careful apprentice searching for a hidden library.',appearance:'Red scarf, copper lantern.',direction:'Hushed, almost questioning.',changes:[{id:id(),at:book.passages[2].id,excerpt:book.passages[2].text,description:'Mara recognises the old doorway and takes the lead.',direction:'Her voice steadies. Let the last word land.'}]});showPassages();store();
};
function check(x){if(!x)throw Error('This file is incomplete, incompatible or damaged. Your draft was kept.');}
const str=(s,n)=>typeof s==='string'&&s.length<=n;
async function checkVoice(v){
 check(v?.schema===1&&str(v.brief,600)&&str(v.words,400)&&str(v.model,180)&&str(v.revision,100)&&str(v.wav,3100000)&&/^[0-9a-f]{64}$/.test(v.sha256));
 const b=atob(v.wav);check(b.startsWith('RIFF')&&b.slice(8,12)==='WAVE'&&b.length>24000);
 const h=await crypto.subtle.digest('SHA-256',Uint8Array.from(b,c=>c.charCodeAt(0)));
 check(Array.from(new Uint8Array(h),c=>c.toString(16).padStart(2,'0')).join('')===v.sha256);
 return v;
}
async function validate(v){
 if(v?.format==='voice-lab/book-1'){
  for(const r of v.roles)Object.assign(r,{description:'',appearance:'',direction:'',changes:[]});
  v.format='voice-lab/book-2';
 }
 if(v.series)check(str(v.series.id,64)&&v.series.id&&Number.isSafeInteger(v.series.volume)&&v.series.volume>1&&str(v.series.previous,64)&&str(v.series.title,200));
 check(v?.format==='voice-lab/book-2'&&str(v.id,64)&&v.id&&str(v.title,200)&&str(v.text,limit)&&!v.text.includes('\r')&&Array.isArray(v.roles)&&v.roles.length>0&&Array.isArray(v.passages)&&Array.isArray(v.auditions));
 const ids=new Set(),names=new Set(),voices=new Set(['','brief',...actors.map(a=>a.voiceId)]);
 for(const t of v.auditions){await checkVoice(t);check(!voices.has(t.sha256));voices.add(t.sha256);}
 for(const r of v.roles){
  check(r&&str(r.id,64)&&r.id&&str(r.name,65)&&r.name.trim()&&str(r.brief,600)&&str(r.notes,8000)&&!ids.has(r.id)&&voices.has(r.voice)&&!names.has(r.name.toLowerCase()));
  ids.add(r.id);names.add(r.name.toLowerCase());
 }
 const phrases=textParts(v.text),seen=new Set();check(v.passages.length===phrases.length);
 v.passages.forEach((p,i)=>{check(str(p.id,64)&&p.id&&!seen.has(p.id)&&p.text===phrases[i]&&(p.role===''||ids.has(p.role)));seen.add(p.id);});
 validateArcs(v,voices);
 return v;
}
$('import').onclick=()=>$('source').click();
$('source').onchange=async e=>{
 const f=e.target.files[0];e.target.value='';if(!f)return;
 try{
  check(f.size<128*1024*1024);
  const s=await f.text();let v;
  if(/\.json$/i.test(f.name))v=await validate(JSON.parse(s));
  else{
   check(/\.(txt|md|markdown)$/i.test(f.name)&&s.length<=limit&&!s.includes('\0')&&!s.includes('\ufffd'));
   v=fresh();v.title=f.name.replace(/\.[^.]*$/,'').slice(0,200);v.text=s.replace(/\r\n?/g,'\n');
   v.passages=textParts(v.text).map(text=>({id:id(),text,role:''}));
  }
  if(dirty&&!confirm('Replace your draft? Save first to keep the current work.'))return;
  clearTimeout(timer);book=v;show();warn('');clean();
 }catch(err){warn('Open failed. '+err.message);}
};
function saveVoice(v){saveData('audition-'+v.sha256.slice(0,10)+'.json',v);}
function offer(v){
 pending=v;$('voiceResult').hidden=false;
 $('custom').src='data:audio/wav;base64,'+v.wav;
 T('message','Preview ready. Save the audition or choose it for '+active.name+'.');
}
function accept(v){
 if(!book.auditions.some(a=>a.sha256===v.sha256))book.auditions.push(v);
 active.brief=v.brief;selectVoice(v.sha256);
}
$('openVoice').onclick=()=>$('voiceFile').click();
$('voiceFile').onchange=async e=>{
 const f=e.target.files[0];e.target.value='';if(!f)return;
 try{check(f.size<3800000);const v=await checkVoice(JSON.parse(await f.text()));warn('');offer(v);$('design').hidden=false;}
 catch(err){warn('Audition unavailable. '+err.message);}
};
$('use').onclick=()=>{if(pending)accept(pending);};
$('downloadVoice').onclick=()=>{if(pending)saveVoice(pending);};
$('generate').disabled=!armed;
T('availability',armed?'Only the description goes to the configured renderer. Each audition uses a fixed English sentence. No manuscript text is sent.':'Draft mode. Save the book with this description. For audio, open the project using Voice Lab with a configured speech engine.');
$('generate').onclick=async()=>{
 if(!armed||waiting)return;
 const target=active, brief=target.brief.trim();
 if(brief.length<8)return T('message','Add a little more detail about the voice.');
 waiting=true;$('generate').disabled=true;T('message','Creating a new audition…');
 try{
  const res=await fetch('/audition',{method:'POST',headers:{'Content-Type':'application/json','X-Voice-Lab':engine},body:JSON.stringify({brief})});
  if(!res.ok)throw Error(res.status===409?'The speech machine is busy. Your brief is saved in the draft.':'The renderer is unavailable. Your draft is unchanged.');
  const v=await checkVoice(await res.json());check(v.brief===brief);
  if(active===target&&active.voice==='brief'&&active.brief.trim()===brief)offer(v);
  else{saveVoice(v);warn('You changed roles. The audition downloaded separately.');}
 }catch(err){T('message',err.message);}finally{waiting=false;$('generate').disabled=false;}
};
window.onbeforeunload=e=>{if(dirty||waiting){e.preventDefault();e.returnValue='';}};
$('back').hidden=!window.CATALOG.edition;
$('manuscript').maxLength=limit;

const fields=['description','appearance','direction'];
const fieldLabels={description:'Character',appearance:'Appearance',direction:'Delivery',voice:'Voice'};
let cursor=0;
function validateArcs(v,voices){
 const keys=new Set();
 for(const r of v.roles){
  const at=new Set();
  check(Array.isArray(r.changes)&&fields.every(k=>str(r[k],k==='description'?4000:2000)));
  for(const c of r.changes){
   check(c&&str(c.id,64)&&c.id&&!keys.has(c.id)&&str(c.at,64)&&c.at&&!at.has(c.at)&&str(c.excerpt,160));
   check(fields.every(k=>!(k in c)||str(c[k],k==='description'?4000:2000)));
   check(!('voice' in c)||(voices.has(c.voice)&&c.voice!=='brief'));
   check([...fields,'voice'].some(k=>k in c));
   keys.add(c.id);at.add(c.at);
  }
 }
}
function ordered(r){
 const pos=new Map(book.passages.map((p,i)=>[p.id,i]));
 return r.changes.map(c=>({c,i:pos.get(c.at)??-1})).sort((a,b)=>a.i-b.i);
}
function atLine(r,index){
 const state={};
 for(const k of [...fields,'voice','revision','recipe'])state[k]=r[k];
 for(const {c,i} of ordered(r)){
  if(i<0||i>index)continue;
  for(const k of fields)if(k in c)state[k]=c[k];
  if('voice' in c)for(const k of ['voice','revision','recipe'])state[k]=c[k]??null;
 }
 return state;
}
function voiceName(v){
 return byVoice(v)?.id||(v==='brief'?'Awaiting audition':v?'Original audition · '+v.slice(0,8):'Uncast');
}
function closeChange(){$('changeEditor').hidden=true;}
function go(i){
 if(!Number.isInteger(i)||i<0||i>=book.passages.length)return warn('Choose a line in this book.');
 cursor=i;page=Math.floor(cursor/12);closeChange();warn('');showPassages();
}
function arc(){
 const p=book.passages[cursor],state=atLine(active,cursor),changes=ordered(active);
 booth(p);
 T('character',active.name);$('line').max=book.passages.length;
 $('line').value=p?cursor+1:'';$('line').disabled=$('jump').disabled=$('change').disabled=!p;
 T('lineText',p?p.text.slice(0,300):'Write a passage to start the timeline.');
 const panel=$('resolved');panel.replaceChildren();
 for(const k of [...fields,'voice']){
  const key=document.createElement('strong'),val=document.createElement('span');
  key.textContent=fieldLabels[k]; val.textContent=k==='voice'?voiceName(state.voice):state[k]||'Open';
  panel.append(key,val);
 }
 const list=$('changes');list.replaceChildren();
 for(const {c,i} of changes){
  const row=document.createElement('div'),label=document.createElement('button');
  row.className='row milestone';
  if(i<0)row.classList.add('warning');
  label.textContent=i<0?'Missing line · '+c.excerpt.slice(0,50):'Line '+(i+1)+' · '+[...fields,'voice'].filter(k=>k in c).map(k=>fieldLabels[k]).join(', ');
  label.disabled=i<0;label.onclick=()=>go(i);label.className='link';
  const drop=document.createElement('button');drop.textContent='Remove';
  drop.onclick=()=>{if(confirm('Remove this change from '+active.name+'?')){active.changes=active.changes.filter(x=>x!==c);closeChange();store();arc();}};
  row.append(label);
  if(i<0&&p){
   const move=document.createElement('button');move.textContent='Attach to line '+(cursor+1);
   move.disabled=changes.some(x=>x.i===cursor);
   move.onclick=()=>{c.at=p.id;c.excerpt=p.text.slice(0,160);closeChange();store();arc();};row.append(move);
  }
  row.append(drop);list.append(row);
 }
 const here=changes.find(x=>x.i===cursor)?.c;
 T('change',here?'Edit change at line '+(cursor+1):'Add change from this line');
 const impact=[];
 if(here)for(const k of [...fields,'voice']){
  if(!(k in here))continue;
  const boundary=changes.find(x=>x.i>cursor&&k in x.c)?.i??book.passages.length;
  const spoken=book.passages.slice(cursor,boundary).filter(x=>x.role===active.id).length;
  impact.push(fieldLabels[k]+' through line '+boundary+' · '+spoken+' speaking passage'+(spoken===1?'':'s'));
 }
 T('impact',changes.some(x=>x.i<0)?'A change lost its passage. Attach or remove it before production.':impact.join('\n'));
}
for(const k of fields)$(k).oninput=e=>{active[k]=e.target.value;store();arc();};
$('jump').onclick=()=>go(Number($('line').value)-1);
$('line').onkeydown=e=>{if(e.key==='Enter')$('jump').click();};
$('change').onclick=()=>{
 const p=book.passages[cursor];if(!p)return;
 const prior=atLine(active,cursor-1),c=active.changes.find(x=>x.at===p.id);
 T('changeTitle',active.name+' from line '+(cursor+1));
 for(const k of fields){
  const el=$('delta-'+k);el.value=c?.[k]??'';el.placeholder=prior[k]?'Keep · '+prior[k]:'Leave unchanged';
 }
 const sel=$('delta-voice');sel.replaceChildren();opt(sel,'inherit','Keep · '+voiceName(prior.voice));
 opt(sel,'','Leave uncast');
 for(const a of actors)opt(sel,a.voiceId,a.id);
 for(const v of book.auditions)opt(sel,v.sha256,voiceName(v.sha256));
 sel.value=c?.voice??'inherit';$('changeEditor').hidden=false;
 $('delta-description').focus();
};
$('cancel').onclick=closeChange;
$('apply').onclick=()=>{
 const p=book.passages[cursor];if(!p||$('changeEditor').hidden)return;
 const old=active.changes.find(x=>x.at===p.id),v=$('delta-voice').value;
 const c={id:old?.id??id(),at:p.id,excerpt:p.text.slice(0,160)};
 for(const k of fields){const s=$('delta-'+k).value.trim();if(s)c[k]=s;}
 if(v!=='inherit'){
  const a=byVoice(v);
  Object.assign(c,{voice:v,revision:a?.revision??null,recipe:a?.recipe??null});
 }
 if(![...fields,'voice'].some(k=>k in c))return warn('Describe a change, pick a different voice or cancel.');
 active.changes=active.changes.filter(x=>x!==old);active.changes.push(c);
 closeChange();warn('');store();arc();
};

const canRead=armed&&document.querySelector('meta[name=passages]').content==='ON';
let readingBusy=false,lastRead='',currentRead='';
function booth(p){
 T('volume',book.series?'Volume '+book.series.volume+' · follows '+book.series.title:'Start a separate volume from this draft.');
 $('passageBooth').hidden=!canRead||!p;
 if(!canRead||!p){$('reading').pause();currentRead='';return;}
 const r=book.roles.find(x=>x.id===p.role),state=r&&atLine(r,cursor),actor=byVoice(state?.voice);
 currentRead=JSON.stringify([p.id,p.text,r?.id,state?.voice,state?.recipe]);
 if(lastRead!==currentRead){$('reading').pause();$('reading').hidden=$('saveReading').hidden=true;if(!readingBusy)T('readStatus','');}
 const long=p.text.length>360||p.text.split(/\s+/).length>55;
 const needs=actor&&(state.revision!==actor.revision||state.recipe!==actor.recipe);
 T('passageTitle','Line '+(cursor+1)+' · '+(r?r.name:'Select a speaker')+' · '+(actor?.id||'Choose a catalog voice'));
 $('readLine').disabled=readingBusy||!actor||long||!!needs;
 if(long)T('readStatus','For a preview, split this passage at a sentence boundary with a blank line.');
 else if(needs)T('readStatus','The voice reference has changed. Reconfirm the cast before recording.');
}
$('readLine').onclick=async()=>{
 if(readingBusy||$('readLine').disabled)return;
 const p=book.passages[cursor],speaker=book.roles.find(x=>x.id===p.role),actor=byVoice(atLine(speaker,cursor).voice);
 const target=currentRead,n=cursor+1;
 readingBusy=$('readLine').disabled=true;T('readStatus','Recording line '+n+'…');
 try{
  const res=await fetch('/passage',{method:'POST',headers:{'Content-Type':'application/json','X-Voice-Lab':engine},body:JSON.stringify({actor:actor.id,brief:p.text})});
  if(!res.ok)throw Error(res.status===409?'The speech worker is busy. Try again later.':'Could not record this passage.');
  const out=await res.json();check(out.words===p.text&&out.actor===actor.id);
  const h=await crypto.subtle.digest('SHA-256',Uint8Array.from(atob(out.wav),c=>c.charCodeAt(0)));
  check(Array.from(new Uint8Array(h),c=>c.toString(16).padStart(2,'0')).join('')===out.sha256);
  if(currentRead!==target){T('readStatus','The passage or voice changed. The previous take was discarded.');return;}
  lastRead=target;
  const audio=$('reading'),link=$('saveReading');
  audio.src=link.href='data:audio/wav;base64,'+out.wav;
  link.download='Line-'+n+'-'+actor.id+'-'+out.sha256.slice(0,8)+'.wav';
  audio.hidden=link.hidden=false;
  T('readStatus','Line '+n+' · '+actor.id+' · Save this WAV separately.');
  await audio.play().catch(()=>{});
 }catch(err){T('readStatus',err.message);}
 finally{readingBusy=false;const status=$('readStatus').textContent;booth(book.passages[cursor]);T('readStatus',status);}
};
$('sequel').onclick=()=>{
 sync();
 if(waiting||readingBusy)return warn('Wait until the recording is complete.');
 if(dirty)return warn('Save this book before starting the next volume.');
 if(!book.passages.length)return warn('Open or write a book first.');
 const seen=new Set(book.passages.map(p=>p.id));
 if(book.roles.some(r=>r.changes.some(c=>!seen.has(c.at))))return warn('Reattach or remove missing character changes first.');
 if(!confirm('Start a blank volume with this final cast? Keep your saved copy of the current book.'))return;
 const next=fresh();
 next.series={id:book.series?.id||book.id,volume:(book.series?.volume||1)+1,previous:book.id,title:book.title};
 next.title='Volume '+next.series.volume;
 next.roles=book.roles.map(r=>({...r,...atLine(r,book.passages.length-1),changes:[]}));
 next.auditions=book.auditions.filter(v=>next.roles.some(r=>r.voice===v.sha256));
 book=next;warn('');show();store();
};
show();
