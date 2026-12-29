'use strict';
const study=window.PILOT, $=id=>document.getElementById(id), cast=study.cast, tasks=study.course.tests;
const all=q=>Array.from(document.querySelectorAll(q));
const surname=x=>cast.find(y=>y.id===x), task=x=>tasks.find(y=>y.id===x);
const key=(v,m)=>v+'/'+m, recording=(k,style)=>study.clips[k+'.'+style];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const set=(id,s)=>{$(id).textContent=s};
const options=x=>x.map(([k,v])=>'<option value="'+esc(k)+'">'+esc(v)+'</option>').join('');
const variants=['plain','phrased','repeat'];
const pairs=cast.flatMap(a=>tasks.map(t=>key(a.id,t.id)));
const flags=k=>[...new Set(variants.flatMap(v=>recording(k,v).flags))];
const marked=pairs.filter(k=>flags(k).length);
const quick=['Eleanor/demo','James/math','Priya/code','Grace/feedback','Emma/socratic','Thomas/access','Arthur/documentary','Noah/seminar'].filter(k=>pairs.includes(k));
const queues={quick:quick.length?quick:pairs,all:pairs,review:marked};
const queueName={quick:'Short tour',all:'All pairs',review:'Check by ear'};
const storageKey='voice-lab.v1.'+study.id;
const state={scores:{},casting:{},salt:crypto.getRandomValues(new Uint32Array(1))[0],pair:queues.quick[0],queue:'quick',reveal:false,hidden:false};
let view='story';

function order(pair,salt=state.salt){
 let n=(pairs.indexOf(pair)+1)^salt;
 n=Math.imul(n^(n>>>16),0x45d9f3b);n=Math.imul(n^(n>>>16),0x45d9f3b);
 return (n^(n>>>16))&1?['plain','phrased']:['phrased','plain'];
}
function values(){return {schema:1,study:study.id,salt:state.salt,pair:state.pair,queue:state.queue,scores:state.scores,casting:state.casting};}
function warn(s){set('error',s);$('error').hidden=!s;}
function readReview(r){
 if(r?.schema!==1||r.study!==study.id||!Number.isInteger(r.salt)||r.salt<0||r.salt>4294967295||
     !pairs.includes(r.pair)||!Object.hasOwn(queues,r.queue)||!queues[r.queue].includes(r.pair)||
     !r.scores||typeof r.scores!=='object'||Array.isArray(r.scores))throw Error('Wrong study or invalid review.');
 if(!r.casting||Array.isArray(r.casting)||typeof r.casting!=='object')throw Error('Missing scene ratings.');
 const scores={};
 for(const [k,v] of Object.entries(r.scores)){
  if(!pairs.includes(k)||!['plain','phrased','both','neither',''].includes(v?.pick)||
      !['unchecked','yes','unsure','no'].includes(v.identity)||typeof v.note!=='string'||v.note.length>1500||
      typeof v.mistake!=='boolean'||typeof v.revealed!=='boolean'||typeof v.beforeReveal!=='boolean'||v.first!==order(k,r.salt)[0])
      throw Error('Review contains an invalid rating. No changes made.');
  scores[k]={pick:v.pick,identity:v.identity,mistake:v.mistake,note:v.note,first:v.first,revealed:v.revealed,beforeReveal:v.beforeReveal};
 }
 const casting={};
 for(const [i,v] of Object.entries(r.casting||{})){
   if(!study.scene.lines.some(l=>l.take===i)||!['keep','retake','recast'].includes(v))throw Error('Invalid casting note.');
   casting[i]=v;
 }
 return {scores,casting,salt:r.salt,pair:r.pair,queue:r.queue};
}
function updateCount(){
 const n=Object.values(state.scores).filter(v=>v.pick).length;
 const storyView=view==='story', total=storyView?study.scene.lines.length:pairs.length, rated=storyView?Object.keys(state.casting).length:n;
 set('count',rated+' of '+total+(storyView?' lines rated':' pairs rated'));$('progress').max=total;$('progress').value=rated;
}
function persist(){
 updateCount();
 try{localStorage.setItem(storageKey,JSON.stringify(values()));set('saveStatus','Saved in this browser');}
 catch{set('saveStatus','Temporary session. Export to keep ratings.');}
}
$('export').onclick=()=>{
 const url=URL.createObjectURL(new Blob([JSON.stringify(values(),null,2)],{type:'application/json'}));
 const link=document.createElement('a');link.href=url;link.download='voice-lab-'+study.id.slice(0,7)+'-'+state.salt+'.json';link.click();
 setTimeout(()=>URL.revokeObjectURL(url),10000);
};
$('restore').onclick=()=>$('upload').click();
$('upload').onchange=async e=>{
 const f=e.target.files?.[0];e.target.value='';if(!f)return;
 try{
  if(f.size>Math.max(2e6,8000*pairs.length))throw Error('Review file too large.');
  const imported=readReview(JSON.parse(await f.text()));
  if((Object.keys(state.scores).length||Object.keys(state.casting).length)&& !confirm('Replace this browser’s ratings with the imported review? Export first if you want to keep both.'))return;
  Object.assign(state,imported);warn('');go('room');persist();
 }catch(e){warn('Import failed. '+e.message);}
};
try{const prior=localStorage.getItem(storageKey);if(prior)Object.assign(state,readReview(JSON.parse(prior)));}
catch(e){warn('No usable local review. Use Import to restore a saved copy.');}

const audio=$('audio');
let current='',queue=[],generation=0;
function progress(){
 for(const el of all('.player')){
  const here=el.dataset.clip===current;
  el.classList.toggle('playing',here);
  el.querySelector('.icon').innerHTML=here?stopIcon:playIcon;
  const clip=el.querySelector('clipPath rect');
  clip.setAttribute('width',here?Math.min(300,300*audio.currentTime/(audio.duration||10)):0);
 }
}
function stopAudio(){
 if(typeof haltScene==="function")haltScene();
 generation++;queue=[];audio.pause();audio.onended=null;audio.onerror=null;current='';$('now').hidden=true;progress();
}
function advance(n){
 if(n!==generation)return;
 if(!queue.length){stopAudio();return;}
 const [name,title]=queue.shift();current=name;
 $('now').hidden=false;set('what',title);
 const problem=()=>{if(n===generation){stopAudio();warn('Unable to play this clip. Keep the Audio folder beside Start Here.html.');}};
 audio.onerror=problem;audio.onended=()=>setTimeout(()=>advance(n),350);
 audio.src='Audio/'+name+'.wav';audio.play().catch(problem);progress();
}
function play(lines,toggle=true){
 const active=lines[0][0]===current;stopAudio();
 if(active&&toggle)return;
 queue=lines.slice();advance(generation);
}
function playCommon(name){play([[key(name,'anchor')+'.plain',name+' · Common line']]);}
$('anchor').onclick=()=>playCommon($('actor').value);
$('stop').onclick=stopAudio;audio.ontimeupdate=progress;
document.addEventListener('keydown',e=>{
 if(e.code==='Space'&&current&&!['INPUT','TEXTAREA','SELECT','BUTTON'].includes(e.target.tagName)){
  e.preventDefault();stopAudio();
 }else if(e.key==='Escape'&&current){stopAudio();}
});
const playIcon='<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 3 L17 10 L5 17Z" fill="currentColor"/></svg>';
const stopIcon='<svg viewBox="0 0 20 20" aria-hidden="true"><rect x="5" y="5" width="10" height="10" fill="currentColor"/></svg>';
function player(key,tag){
 const c=study.clips[key], path=c.bars.map((n,i)=>'M'+(1.5+3*i)+' '+(23-Math.max(.75,n*.198))+'v'+2*Math.max(.75,n*.198)).join(' ');
 const mask='progress'+tag;
 return '<button class="player" data-clip="'+key+'" id="p'+tag+'"><span class="icon">'+playIcon+'</span>Take '+tag+
 '<svg aria-hidden="true" preserveAspectRatio="none" viewBox="0 0 300 46"><defs><clipPath id="'+mask+'"><rect width="0" height="46"/></clipPath></defs><g stroke-width="1.75" stroke-linecap="round"><path d="'+path+'" stroke="#76a499"/><path d="'+path+'" stroke="#092e28" clip-path="url(#'+mask+')"/></g></svg><time>'+
 c.seconds.toFixed(1)+' s</time></button>';
}
const desc={plain:'Plain reading',phrased:'Alternate punctuation',repeat:'Plain reading · different seed'};
function details(){
 const [a,m]=state.pair.split('/'), test=task(m);
 $('information').hidden=!state.reveal;
 set('reveal',state.reveal?'Hide take details':'Reveal takes');
 if(!state.reveal)return;
 $('information').innerHTML=[...order(state.pair),'repeat'].map((variant,i)=>{
    const c=recording(state.pair,variant), label=['A','B','Repeat'][i];
    return '<div class="info"><strong>'+label+' · '+desc[variant]+'</strong> &nbsp; '+c.wpm+' scripted words/min · '+c.pauseSeconds.toFixed(2)+' s internal quiet'+
      '<p>'+esc(test[variant==='repeat'?'plain':variant])+'</p><div class="dim">Automatic transcript &nbsp; '+esc(c.heard)+'</div>'+
      (c.flags.length?'<div class="warning">Check by ear · '+esc(c.flags.join(', '))+(c.missing.length?' · '+esc(c.missing.join(', ')):'')+(c.closest!==a?' · closer to '+esc(c.closest)+' in the model comparison':'')+'</div>':'')+'</div>';
 }).join('')+'<div class="dim">The repeat uses the original punctuation and a different random seed. Counted quiet intervals are at least 150 ms. Transcript and voice comparisons can both be wrong.</div>';
}
function blank(){
 return {pick:'',identity:'unchecked',note:'',mistake:false,first:order(state.pair)[0],revealed:false,beforeReveal:false};
}
function change(patch){
 const old=state.scores[state.pair]||blank();
 const v=Object.assign({},old,patch);
 if(Object.hasOwn(patch,'pick'))v.beforeReveal=!!v.pick&&!v.revealed;
 if(!v.pick&&!v.note&&!v.mistake&&v.identity==='unchecked'&&!v.revealed)delete state.scores[state.pair];
 else state.scores[state.pair]=v;
 persist();rated();
}
function rated(){
 const v=state.scores[state.pair]||blank();
 for(const b of all('[data-vote]')){
   const item=b.dataset.vote, value=item==='A'?v.first:item==='B'?order(state.pair)[1]:item;
   b.setAttribute('aria-pressed',String(v.pick===value));
 }
 let message=v.pick?'Rating recorded':'No rating yet';
 if(v.revealed) message+=v.beforeReveal?' · rated before reveal':' · details viewed';
 set('history',message);
}
for(const b of all('[data-vote]'))b.onclick=()=>{
 const key=b.dataset.vote;
 change({pick:key==='A'?order(state.pair)[0]:key==='B'?order(state.pair)[1]:key});
};
$('undo').onclick=()=>change({pick:''});
$('detail').oninput=e=>change({note:e.target.value});
$('identity').onchange=e=>change({identity:e.target.value});
$('mistake').onchange=e=>change({mistake:e.target.checked});
$('reveal').onclick=()=>{state.reveal=!state.reveal;if(state.reveal)change({revealed:true});details();};
function toggleText(){
 $('words').hidden=state.hidden;$('silent').hidden=!state.hidden;
 set('showText',state.hidden?'Show words':'Hide words');
}
$('showText').onclick=()=>{state.hidden=!state.hidden;toggleText();};
$('actor').innerHTML=options(cast.map(a=>[a.id,a.id]));
$('mode').innerHTML=options(tasks.map(t=>[t.id,t.name]));
$('queue').innerHTML=options(Object.entries(queues).filter(([_,q])=>q.length).map(([k,q])=>[k,queueName[k]+' ('+q.length+')']));
function choose(pair,source=state.queue){
 if(!pairs.includes(pair))return;
 stopAudio();state.pair=pair;state.queue=queues[source].includes(pair)?source:'all';
 state.reveal=false;
 const [actor,mode]=pair.split('/'),a=surname(actor),t=task(mode);
 $('actor').value=actor;$('mode').value=mode;$('queue').value=state.queue;
 set('role',a.role);set('badge',actor[0]);set('status',a.status==='saved'?'Saved voice':'New candidate');
 set('question',t.listen);set('reference',study.course.common);set('topic',t.topic);
 set('formula',t.display||'');$('formula').hidden=!t.display;
 set('quote',t.plain);
 toggleText();
 const list=queues[state.queue];set('place','Pair '+(list.indexOf(pair)+1)+' of '+list.length+' · '+queueName[state.queue]);
 const names=order(pair).map((kind,i)=>[pair+'.'+kind,actor+' · '+t.name+' · Take '+(i?'B':'A')]);
 $('players').innerHTML=names.map(([k],i)=>player(k,i?'B':'A')).join('');
 $('pA').onclick=()=>play([names[0]]);$('pB').onclick=()=>play([names[1]]);
 $('both').onclick=()=>play(names,false);
 $('repeat').onclick=()=>play([[pair+'.repeat',actor+' · Neutral repeat']]);
 const v=state.scores[pair]||blank();
 $('detail').value=v.note;$('mistake').checked=v.mistake;$('identity').value=v.identity;
 details();rated();persist();
}
function move(offset,skip=false){
 let q=queues[state.queue], i=q.indexOf(state.pair);
 for(let step=1;step<=q.length;step++){
   let k=q[(i+q.length+step*offset)%q.length];
   if(!skip||!state.scores[k]?.pick){choose(k);return;}
 }
 set('history','Queue complete. Export your reviews.');
}
$('actor').onchange=$('mode').onchange=()=>choose(key($('actor').value,$('mode').value),'all');
$('queue').onchange=()=>choose(queues[$('queue').value][0],$('queue').value);
$('prev').onclick=()=>move(-1);$('next').onclick=()=>move(1);$('unrated').onclick=()=>move(1,true);


function showCast(){
 $('cast').innerHTML='<div class="card summary"><h2>One passage, '+cast.length+' voices</h2><p>'+esc(study.course.common)+'</p><div class="controls"><a href="Meet%20the%20cast.mp3">Play the full cast reel</a> · <a href="Meet%20the%20cast.txt">Open timestamps</a></div><p class="dim">Each voice is synthetic. Roles and descriptions are casting intentions. The candidate voices are separate from the installed studio.</p></div>'+
 '<div class="castcards">'+cast.map(a=>'<article class="card actorcard"><div class="person"><b>'+a.id[0]+'</b><div><h3>'+esc(a.id)+'</h3><span class="dim">'+(a.status==='candidate'?'New candidate':'Saved voice')+' · v'+a.rev+'</span></div></div><p>'+esc(a.role)+'</p>'+
 (a.brief?'<details><summary>Design request</summary>'+esc(a.brief)+'</details>':'')+
 '<div class="actions"><button data-scene="'+a.id+'">In role</button><button data-hear="'+a.id+'">Sample</button><button class="green" data-open="'+a.id+'">Test</button></div></article>').join('')+'</div>';
 for(const b of all('[data-scene]'))b.onclick=()=>{go('story');playFrom(study.scene.lines.findIndex(y=>y.actor===b.dataset.scene),true);};
 for(const b of all('[data-hear]'))b.onclick=()=>playCommon(b.dataset.hear);
 for(const b of all('[data-open]'))b.onclick=()=>{choose(key(b.dataset.open,$('mode').value),'all');go('room');};
}
function showGrid(){
 $('grid').innerHTML='<div class="card summary"><h2>'+pairs.length+' listening decisions</h2><p>Each cell holds two readings and a neutral repeat. Select a cell to compare. Green means rated. Orange suggests a check by ear. A machine flag is only a prompt.</p>'+
 '<p class="dim">An empty rating leaves the recordings available. No rating here approves an actor for publication.</p></div><div class="gridbox card"><table><thead><tr><th scope="col">Voice</th>'+
 tasks.map(t=>'<th class="angled" scope="col"><span>'+esc(t.name)+'</span></th>').join('')+'</tr></thead><tbody>'+
 cast.map(a=>'<tr><th scope="row">'+a.id+'</th>'+tasks.map(t=>{
  const k=key(a.id,t.id),p=state.scores[k]?.pick, f=flags(k);
  const label=p?p==='both'?'Both':p==='neither'?'None':order(k)[0]===p?'A':'B':f.length?'Ear':'Try';
  const hint=[a.id,t.name,p?'Rated '+label:'Unrated',...f].join(' · ');
  return '<td><button class="cell '+(p?'done':f.length?'flag':'')+'" data-key="'+k+'" title="'+esc(hint)+'" aria-label="'+esc(hint)+'">'+label+'</button></td>';
 }).join('')+'</tr>').join('')+'</tbody></table></div>';
 for(const b of all('[data-key]'))b.onclick=()=>{choose(b.dataset.key,'all');go('room');};
}
function showNotes(){
 const a=study.summary;
 $('notes').innerHTML='<article class="card prose"><h2>Start with eight pairs</h2><p>Listen to the speaker’s common line, then play A and B. Pick the one that works for the stated teaching goal. Use <b>Both work</b> or <b>Neither</b> when appropriate. Flag any wrong words. Reveal the details and listen to the neutral repeat. Export your reviews before moving this folder or changing browsers.</p>'+
 '<p>The scene rating applies to that specific line only. Keep a voice and mark just one line for another take. The first tour samples contrasting lessons. Switch to <b>All pairs</b> or <b>Check by ear</b> for the remainder. You can hide the words and try typing the code or reconstructing the scale calculation before revealing them.</p>'+
 '<h2>What changed?</h2><p>The words, synthetic reader, seed and batch position are matched within a pair. Only punctuation and sentence boundaries change. The repeat keeps the plain script and varies the seed. Labels A and B are shuffled by pair for each new reviewer. The task title and the listening direction are for you. The reader never sees those instructions. The displayed script uses ordinary punctuation regardless of which take plays first.</p>'+
 '<p>The listening copies use constant gain per clip. Timing, pitch and pauses are untouched. The speech engine is Qwen3-TTS Base. The twelve candidate references used VoiceDesign. No person was recorded for this experiment.</p>'+
 '<h2>What the checks found</h2><p>'+a.match+' of '+a.rows+' automatic transcripts matched after basic English spelling, number and symbol normalization. The recognizer can still miss clipped words, incorrect stress or a change in meaning. The clips total '+a.minutes+' minutes.</p>'+
 '<p>'+a.otherVoice+' teaching takes scored closer to another actor than their own single common-line recording. '+a.flaggedCases+' pairs are in the review queue. Using three other passages as references left six flags. Using all thirteen other passages left none. These checks reuse the speech model, so they cannot establish what a listener will hear. Compare with the common line and use your own judgment.</p>'+
 '<p><b>Before planning a production system</b> &nbsp; <a href="Pre-plan.html">Read the findings and decisions</a></p>'+
 '<h2>Study files</h2><p><a href="Evidence/catalog.json">Voice recipes</a> · <a href="Evidence/delivery-tests.json">Test scripts</a> · <a href="Evidence/readings.csv">All clips</a> · <a href="Evidence/delivery.csv">Timing by task</a> · <a href="Evidence/sensitivity.csv">Voice comparison</a></p>'+
 '<p class="dim">Local study '+esc(study.id.slice(0,12))+' · Scores stay in this browser unless you export them. Import accepts this recording set only. Use a separate browser profile for each independent reviewer.</p></article>';
}
function go(page){
 stopAudio();view=page;updateCount();
 const names={story:study.scene.title, timing:'Timing control',room:'Listening room',cast:'Voice catalog',grid:'Teaching tasks',notes:'Field notes'};
 for(const b of all('[data-page]')){
   b.setAttribute('aria-pressed',String(b.dataset.page===page));
   $(b.dataset.page).hidden=b.dataset.page!==page;
 }
 set('title',names[page]);
 if(page==='room')choose(state.pair);
 if(page==='story')sceneDisplay(true);
 if(page==='timing')timerUpdate();
 if(page==='cast')showCast();
 if(page==='grid')showGrid();
 if(page==='notes')showNotes();
 window.scrollTo(0,0);
}
for(const btn of all('[data-page]'))btn.onclick=()=>go(btn.dataset.page);

const performanceAudio=$('performance'), scene=study.scene, lines=scene.lines;
let idx=-1;
const stamp=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0');
function haltScene(){
 performanceAudio.pause();
}
function sceneDisplay(force=false){
 const t=performanceAudio.currentTime||0;
 $('seek').value=t;set('clock',stamp(t));
 let next=0;for(let i=1;i<lines.length;i++){if(lines[i].start>t+.001)break;next=i;}
 if(next===idx&&!force)return;
 idx=next;const c=lines[idx];
 set('chapter',(c.chapter+1)+' / '+scene.chapters[c.chapter]);set('lineCount',(idx+1)+' of '+lines.length);
 set('who',c.actor);set('job',c.role);set('speech',c.text);
 set('castingLabel','Rate '+c.actor+'’s line');$('casting').value=state.casting[c.take]||'';
 set('lineOnly', 'Replay line');
 for(const b of all('[data-line]'))b.setAttribute('aria-current',String(Number(b.dataset.line)===idx));
 const item=$('cue'+idx), list=$('transcript');
 if($('follow').checked){
   const y=item.offsetTop;
   if(y<list.scrollTop||y+item.offsetHeight>list.scrollTop+list.clientHeight||force)list.scrollTop=Math.max(0,y-55);
 }
}
function runScene(){
 stopAudio();
 if(performanceAudio.ended||performanceAudio.currentTime>=scene.seconds-.04)performanceAudio.currentTime=0;
 performanceAudio.play().catch(e=>{if(e.name!=='AbortError')warn('Cannot open the scene. Keep the Audio folder alongside this page.');});
}
function playFrom(i,justOne=false){
 stopAudio();performanceAudio.currentTime=lines[i].start;sceneDisplay(true);
 if(justOne)play([['line-'+(i+1),lines[i].actor+' · Line '+(i+1)]],false);
 else runScene();
}
$('casting').onpointerdown=stopAudio;
$('casting').onfocus=stopAudio;
$('casting').onchange=()=>{
 const take=lines[idx].take, result=$('casting').value;
 if(result)state.casting[take]=result;else delete state.casting[take];persist();
};
window.addEventListener('resize',()=>{if(view==='story')sceneDisplay(true);});
performanceAudio.addEventListener('timeupdate',()=>sceneDisplay());
performanceAudio.addEventListener('play',()=>set('playScene','Pause scene'));
performanceAudio.addEventListener('pause',()=>set('playScene',performanceAudio.ended?'Play again':performanceAudio.currentTime>0?'Resume scene':'Play scene'));
$('playScene').onclick=()=>performanceAudio.paused?runScene():haltScene();
$('restart').onclick=()=>{performanceAudio.currentTime=0;sceneDisplay(true);runScene();};
$('lineOnly').onclick=()=>playFrom(idx,true);
$('seek').max=scene.seconds;set('length',stamp(Math.round(scene.seconds)));
$('seek').oninput=()=>{if(current)stopAudio();performanceAudio.currentTime=Number($('seek').value);sceneDisplay();};
$('follow').onchange=()=>sceneDisplay(true);
$('transcript').innerHTML=lines.map((c,i)=>
 (i===0||lines[i-1].chapter!==c.chapter?'<div class="sectionTitle">'+esc(scene.chapters[c.chapter])+'</div>':'')+
 '<button data-line="'+i+'" id="cue'+i+'"><span class="lineHead"><strong>'+esc(c.actor)+'</strong><time>'+stamp(c.start)+'</time></span>'+esc(c.text)+'</button>').join('');
for(const b of all('[data-line]'))b.onclick=()=>playFrom(Number(b.dataset.line));
document.addEventListener('keydown',e=>{
 if(e.key==='Escape')stopAudio();
 if(!e.defaultPrevented&&e.code==='Space'&&view==='story'&&!current&&!['BUTTON','TEXTAREA','SELECT','INPUT','A'].includes(e.target.tagName)){
  e.preventDefault();$('playScene').click();
 }
});
$('tour').onclick=()=>{choose(queues.quick[0],'quick');go('room');};
$('openTiming').onclick=()=>go('timing');
$('timerActor').innerHTML=options(cast.map(a=>[a.id,a.id]));
function timerUpdate(){
 const k=$('timerActor').value;
 set('breakLabel','Choose the gap');
 $('timingWarning').hidden=!study.timingChecks.includes(k);
 set('timingWarning','Check the ending of the first question by ear. The recognizer heard “openings” for Edmund. The original takes are retained.');
}
$('timerActor').onchange=()=>{stopAudio();timerUpdate();};
for(const [id,kind,label] of [['shortGap','interval.brief','0.5 s inserted'],['longGap','interval.think','3 s inserted'],['natural','socratic.phrased','Unsplit reading']]){
 $(id).onclick=()=>{const k=$('timerActor').value;set('breakLabel',label);play([[k+'/'+kind,k+' · '+label]],false);};
}
updateCount();persist();go('story');
