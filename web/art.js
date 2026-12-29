'use strict';
const $=s=>document.getElementById(s), ns='http://www.w3.org/2000/svg', data=window.ART, token=document.querySelector('meta[name=engine]').content;
const option=(el,k,text)=>el.add(new Option(text,k));
const say=(msg,bad=false)=>{$('status').textContent=msg;$('status').dataset.error=String(bad);};
const settings=()=>({schema:'voice-lab/illustration-1',style:data.defaults[0],versions:[],prompts:{},brief:data.brief});
let project=settings(),dirty=false,busy=false,svg,selected=0,shape=0,drag;
const records=new Map(),preset=()=>data.presets.find(s=>s.id===project.style);
const choices=()=>project.versions.filter(x=>x.style===project.style);
const current=()=>choices().find(x=>x.id===$('version').value);
const sets=()=>Array.from(svg?.children||[]),group=()=>sets()[selected];
const elements=g=>Array.from(g?.querySelectorAll('path,circle,rect,ellipse,polygon,polyline,line')||[]);
const mark=()=>{dirty=true;say('Unsaved changes · Save project to keep versions');};
const check=(cond,msg='Use a valid 960 × 540 SVG with solid colors.')=>{if(!cond)throw Error(msg);};
function vector(text){
 check(typeof text==='string'&&text.length<120000&&!text.includes('<!')&&!text.includes('<?'));
 const root=new DOMParser().parseFromString(text,'image/svg+xml').documentElement;
 check(root.localName==='svg'&&root.getAttribute('viewBox')==='0 0 960 540'&&root.querySelectorAll('*').length<=800);
 const tags=new Set(['g','rect','polygon','path','circle','ellipse','polyline','line']);
 const attrs=new Set('width height x y x1 y1 x2 y2 rx ry cx cy r transform opacity fill-opacity stroke-opacity d points fill fill-rule stroke stroke-linecap stroke-linejoin stroke-width stroke-dasharray viewBox'.split(' '));
 // Never insert parsed markup. Rebuild a small inert drawing without ids, links, events or style.
 const copy=(src,depth)=>{
  check(depth<=20&&src.namespaceURI===ns&&(depth?tags.has(src.localName):src===root));
  const el=document.createElementNS(ns,src.localName);
  for(const a of src.attributes){
   if(!depth&&a.name==='xmlns')continue;
   if(a.name==='id'||a.name==='data-part'){
    check(/^[a-zA-Z0-9_-]{1,90}$/.test(a.value));el.dataset.part=a.value;continue;
   }
   check(attrs.has(a.name)&&!/[\\:&<>]|url|\/\*/i.test(a.value));
   if(['fill','stroke'].includes(a.name))check(/^(none|#[a-f0-9]{3,8})$/i.test(a.value));
   if(depth||a.name==='viewBox')el.setAttribute(a.name,a.value);
  }
  for(const c of src.children)el.append(copy(c,depth+1));
  return el;
 };
 const clean=copy(root,0);
 check(elements(clean).length>0);
 for(const c of Array.from(clean.children))if(c.localName!=='g'){
  const g=document.createElementNS(ns,'g');c.replaceWith(g);g.append(c);
 }
 return clean;
}
function source(){
 const file=svg.cloneNode(true);
 for(const g of file.querySelectorAll('[data-part]')){g.setAttribute('id',g.dataset.part);delete g.dataset.part;}
 return new XMLSerializer().serializeToString(file);
}
function download(name,text,kind){
 const link=document.createElement('a');
 link.href=URL.createObjectURL(new Blob([text],{type:kind}));link.download=name;link.click();
 setTimeout(()=>URL.revokeObjectURL(link.href),12000);
}
const historyFor=()=>{
 const id=current().id;
 if(!records.has(id))records.set(id,{undo:[],redo:[]});
 return records.get(id);
};
function review(){
 const v=current();
 $('approved').textContent=!v?'Open a drawing to review.':!v.accepted?'Awaiting review':v.accepted===v.source?'Approved · saved for this version':'Drawing changed · review again';
 $('approve').disabled=!v||v.accepted===v.source;
 $('undo').disabled=!v||!historyFor().undo.length;$('redo').disabled=!v||!historyFor().redo.length;
}
function commit(){
 const v=current(),next=source();if(!v||next===v.source)return;
 const h=historyFor();h.undo.push(v.source);if(h.undo.length>80)h.undo.shift();h.redo=[];
 v.source=next;mark();review();
}
function visit(from,to){
 const h=historyFor(),v=current();if(!h[from].length)return;
 h[to].push(v.source);v.source=h[from].pop();paint();mark();
}
function paintColor(){
 const e=elements(group())[shape];if(!e)return;
 const field=colorField(e),v=e.getAttribute(field)||'#000000';
 $('color').value=/^#[a-fA-F0-9]{6}$/.test(v)?v:'#000000';
}
function colorField(e){return e.getAttribute('fill')==='none'||(!e.hasAttribute('fill')&&e.hasAttribute('stroke'))?'stroke':'fill';}
function part(){
 const g=group(),list=elements(g);
 $('group').value=selected;$('shape').replaceChildren();
 list.forEach((e,i)=>option($('shape'),i,(i+1)+' · '+e.localName));
 shape=Math.min(shape,Math.max(0,list.length-1));$('shape').value=shape;paintColor();
 const m=(g?.getAttribute('transform')||'').match(/^translate\((-?\d+) (-?\d+)\)\s*/);
 $('x').value=m?m[1]:0;$('y').value=m?m[2]:0;
}
function reposition(x,y){
 const g=group();if(!g)return;
 const before=(g.getAttribute('transform')||'').replace(/^translate\((-?\d+) (-?\d+)\)\s*/,'');
 const clamp=(v,max)=>Math.max(-max,Math.min(max,Math.round(Number(v)||0)));
 $('x').value=clamp(x,960);$('y').value=clamp(y,540);
 g.setAttribute('transform',('translate('+$('x').value+' '+$('y').value+') '+before).trim());
}
function paint(){
 const v=current();svg=v?vector(v.source):null;drag=null;
 $('canvas').replaceChildren(svg||document.createTextNode('Open an SVG or create an alternate to begin.'));
 $('artName').textContent=preset().name;
 $('group').replaceChildren();sets().forEach((g,i)=>option($('group'),i,g.dataset.part||'Part '+(i+1)));
 $('details').textContent=svg?sets().length+' parts · '+elements(svg).length+' shapes · 960 × 540':'Ready for a drawing';
 $('note').value=v?.note||'';
 for(const el of document.querySelectorAll('.toolbar input,.toolbar select,#export,#note'))el.disabled=!svg;
 if(svg){
   selected=Math.min(selected,sets().length-1);part();
   svg.onpointerdown=event=>{
    const i=sets().findIndex(g=>g.contains(event.target));if(i<0)return;
    selected=i;shape=Math.max(0,elements(group()).indexOf(event.target));part();
    drag=[event.clientX,event.clientY,Number($('x').value),Number($('y').value)];
    svg.setPointerCapture(event.pointerId);
   };
   svg.onpointermove=e=>{
    if(!drag)return;
    const scale=960/svg.getBoundingClientRect().width;
    reposition(drag[2]+(e.clientX-drag[0])*scale,drag[3]+(e.clientY-drag[1])*scale);
   };
   svg.onpointerup=svg.onpointercancel=()=>{if(drag){drag=null;commit();}};
 }
 review();
}
function show(id){
 const p=preset();$('style').value=p.id;
 $('instruction').value=project.prompts[p.id]??p.text;$('brief').value=project.brief;
 $('sampleLabel').hidden=!data.reference||p.id!=='C';
 $('project').hidden=!p.project;$('project').href='Illustrations/'+p.id+'.anicraft';
 $('version').replaceChildren();for(const v of choices())option($('version'),v.id,v.name);
 if(id)$('version').value=id;
 selected=shape=0;paint();
}
function add(text,name,style,prompt){
 const item={style,name,source:text,prompt,note:'',id:crypto.randomUUID()};
 vector(item.source);project.versions.push(item);return item;
}
const promptFor=(p,style,brief)=>[style??p.text,brief??data.brief,data.format].join('\n');
const prompt=()=>[$('instruction').value,($('reference').checked&&project.style==='C'&&data.reference)?data.referenceText+'\n'+data.reference:'',project.brief,data.format].filter(Boolean).join('\n');
for(const p of [...data.presets].sort((a,b)=>Number(data.defaults.includes(b.id))-Number(data.defaults.includes(a.id)))){
 option($('style'),p.id,p.name+(data.defaults.includes(p.id)?' · Default':''));
 if(p.source)add(p.source,'Original · '+p.id,p.id,promptFor(p));
}
if(data.reference)add(data.reference,'First sketch','C','Initial cut-paper design');
$('format').textContent=data.format;
$('style').onchange=e=>{project.style=e.target.value;show();};
$('version').onchange=()=>{selected=shape=0;paint();};
$('group').onchange=e=>{selected=Number(e.target.value);shape=0;part();};
$('shape').onchange=e=>{shape=Number(e.target.value);paintColor();};
$('color').onchange=e=>{const el=elements(group())[shape];if(el){el.setAttribute(colorField(el),e.target.value);commit();}};
for(const k of ['x','y'])$(k).onchange=()=>{reposition($('x').value,$('y').value);commit();};
$('undo').onclick=()=>visit('undo','redo');$('redo').onclick=()=>visit('redo','undo');
$('instruction').oninput=e=>{project.prompts[project.style]=e.target.value;mark();};
$('reset').onclick=()=>{delete project.prompts[project.style];$('instruction').value=preset().text;mark();};
$('brief').oninput=e=>{project.brief=e.target.value;mark();};
$('note').oninput=e=>{current().note=e.target.value;mark();};
$('approve').onclick=()=>{current().accepted=current().source;mark();review();};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText(prompt());say('Prompt copied');}catch{download('Art direction.txt',prompt(),'text/plain');}};
$('export').onclick=()=>download('Storyboard-'+current().id.slice(0,8)+'.svg',source(),'image/svg+xml');
$('save').onclick=()=>{project.current=current()?.id;download('Illustration.voice-lab.json',JSON.stringify(project,null,2),'application/json');dirty=false;say('Download requested · Check your saved file');};
$('load').onclick=()=>$('source').click();
$('source').onchange=async e=>{
 const f=e.target.files[0];e.target.value='';if(!f||busy)return;
 try{
   check(f.size<9000000,'Keep the project under 9 MB.');const text=await f.text();
   if(f.name.toLowerCase().endsWith('.svg')){
     const v=add(text,f.name.slice(0,80),project.style,prompt());show(v.id);mark();return;
   }
   const candidate=JSON.parse(text),known=id=>data.presets.some(p=>p.id===id),seen=new Set();
   check(candidate.schema===settings().schema&&known(candidate.style)&&typeof candidate.brief==='string'&&candidate.brief.length<=5000&&
         candidate.prompts&&Object.entries(candidate.prompts).every(([k,v])=>known(k)&&typeof v==='string'&&v.length<=1500)&&Array.isArray(candidate.versions));
   for(const v of candidate.versions){
      check(known(v.style)&&typeof v.id==='string'&&v.id&&!seen.has(v.id)&&typeof v.name==='string'&&typeof v.note==='string');seen.add(v.id);vector(v.source);
   }
   if(dirty&&!confirm('Replace your working copy with this project?'))return;
   project=candidate;records.clear();dirty=false;show(choices().find(v=>v.id===project.current)?.id);say('Project opened');
 }catch(e){say('Could not open artwork. '+e.message,true);}
};
if(token&&token!=='OFFLINE_TOKEN'&&location.protocol==='http:'){
 $('generate').hidden=false;
 $('cost').textContent='Creating an alternate sends this prompt to the configured model and may use inference credits. It keeps every existing drawing.';
 $('generate').onclick=async()=>{
  if(busy)return;
  const text=prompt(),style=project.style;
  busy=$('generate').disabled=true;say('Drawing a new version…');
  try{
    const res=await fetch('/illustrate',{method:'POST',headers:{'Content-Type':'application/json','X-Voice-Lab':token},body:JSON.stringify({prompt:text})});
    check(res.ok,'The model did not return a usable drawing. Your original is safe.');
    const d=await res.json(),v=add(d.source,'Alternate '+(project.versions.filter(x=>x.style===style).length+1),style,text);
    project.style=style;show(v.id);mark();
  }catch(err){say(err.message,true);}finally{busy=$('generate').disabled=false;}
 };
}
if(data.movie){
 $('film').hidden=false;$('movie').src=$('movie').canPlayType('video/mp4; codecs="avc1.64001f, mp4a.40.2"')?'Illustrations/Light.mp4':'Illustrations/Light.webm';
}
window.onbeforeunload=e=>{if(dirty||busy){e.preventDefault();e.returnValue='';}};
show();
