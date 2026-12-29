import { videoPanel, uploadVideo, validateVideo } from './video.js';
const $ = s => document.querySelector(s);
const materials = ['paper','cups','soft ball','chalk','cardboard','pencils'];
const categoryNames = {game:'Physical game',adventure:'Adventure',creative:'Creative challenge',tradition:'Tradition'};
let parent = null, navigation = 0;
function node(tag, text, cls) { const n=document.createElement(tag); if(text!==undefined)n.textContent=text; if(cls)n.className=cls; return n; }
function button(text, action, cls='secondary') { const b=node('button',text,cls); b.type='button'; b.addEventListener('click',()=>guard(async()=>{b.disabled=true;try{await action();}finally{b.disabled=false;}}));return b; }
async function request(path, method='GET', data) {
  const r=await fetch('/api'+path,{method,headers:data===undefined?{}:{'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data)});
  if(!r.ok){const body=await r.json().catch(()=>({}));throw new Error(Array.isArray(body.detail)?body.detail.map(x=>`${x.loc.slice(1).join(' ')}: ${x.msg}`).join('; '):body.detail||`Request failed (${r.status}).`);}
  return r.json();
}
async function guard(fn) { $('#global-error').hidden=true;try{await fn();}catch(e){const err=$('#global-error');err.textContent=e.message||'Something went wrong. Please try again.';err.hidden=false;} }
function show(id) { navigation++;if(id!=='detail' && location.search) history.replaceState(null,'',location.pathname);document.querySelectorAll('.page').forEach(p=>p.hidden=p.id!==id);document.querySelectorAll('nav button').forEach(b=>{if(b.dataset.page===id||(id==='detail'&&b.dataset.page==='discover'))b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});window.scrollTo(0,0);$('#main').focus({preventScroll:true});return navigation; }
for(const id of ['filter-materials','submit-materials']){ for(const m of materials){const l=node('label');const c=node('input');c.type='checkbox';c.name='materials';c.value=m;l.append(c,document.createTextNode(m));$('#'+id).append(l);} }
const illustrations = new Set(["cup-kingdom","seated-kingdom","color-safari","invisible-restaurant","story-circle","paper-city","quiet-gallery","memory-minute","cardboard-world"]);
const covers = {game:'cup-kingdom', creative:'paper-city', adventure:'color-safari', tradition:'memory-minute'};
function art(x) {
  const img = node('img', undefined, 'art');
  img.alt = '';
  img.src = '/static/art/' + (illustrations.has(x.id) ? x.id : covers[x.category]) + '.svg';
  return img;
}
function meta(x){return `${categoryNames[x.category]} · ${x.minutes} min · ${x.min_players}–${x.max_players} people`;}
function card(x, pending=false){const el=node('article',undefined,'activity');const content=node('div',undefined,'card-content');content.append(node('p',meta(x),'meta'),node('h3',x.title),node('p',x.description));if(pending){const videoBox=node('div');videoBox.hidden=true;content.append(node('p','Awaiting review · not published','meta'),button('Video demonstration',async()=>{videoBox.hidden=!videoBox.hidden;if(!videoBox.hidden&&!videoBox.hasChildNodes())videoBox.append(videoPanel(x));}),videoBox,button('Discard draft',async()=>{if(window.confirm('Discard this unpublished experience?')){await request('/submissions/'+encodeURIComponent(x.id),'DELETE');await workshop();}}));}else content.append(button('View experience →',()=>detail(x.id),'view'));el.append(art(x),content);return el;}

let pool = [], visible = [], category = '';
const tabs = document.querySelectorAll('[data-category]');
function renderCards(items) {
  pool = items;
  visible = items.filter(x => !category || category === x.category);
  for (const tab of tabs) tab.setAttribute('aria-pressed', String(tab.dataset.category === category));
  $('#surprise').disabled = !visible.length;
  $('#cards').replaceChildren(...visible.map(x => card(x)));
  $('#result-count').textContent = String(visible.length);
  if (!visible.length) {
    const empty = node('div', undefined, 'empty');
    empty.append(node('p','No matches. Try more time or a different category.'), button('Clear filters',resetFilters));
    $('#cards').append(empty);
  }
}
for (const tab of tabs) tab.addEventListener('click', () => {
  category = tab.dataset.category;
  renderCards(pool);
});
$('#surprise').addEventListener('click', () => {
  if (visible.length) guard(() => detail(visible[Math.floor(Math.random()*visible.length)].id));
});
function resetFilters() {
  ++navigation;
  category = '';
  $('#filter').reset();
  $('#filter summary').textContent = 'Materials';
  $('#filter details').open = false;
  guard(catalog);
}
document.addEventListener('click', e => {
  if (!e.target.closest('#filter details')) $('#filter details').open = false;
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && $('#filter details').open) {
    $('#filter details').open = false;
    $('#filter summary').focus();
  }
});
$('#filter-materials').addEventListener('change', () => {
  const count = document.querySelectorAll('#filter-materials :checked').length;
  $('#filter summary').textContent = count ? 'Materials ('+count+')' : 'Materials';
});
async function catalog(){const seq=navigation;const data=await request('/experiences');if(seq===navigation)renderCards(data);}
async function detail(id){const seq=show('detail');$('#detail').replaceChildren(node('p','Loading experience…'));
  let result;
  try {
    result = await Promise.all([request('/experiences/'+id), request('/experiences/'+id+'/lineage'), request('/workshop')]);
  } catch (error) {
    if (seq !== navigation) return;
    show('discover');
    await catalog();
    if (navigation === seq + 1) throw error;
    return;
  }
  if (seq !== navigation) return;
  const [x,line,work] = result;
  history.replaceState(null,'',location.pathname+'?experience='+encodeURIComponent(id));
  const back=button('← Back to discovery',async()=>{show('discover');if(!pool.length) await catalog(); else $('#results').scrollIntoView();},'quiet');const layout=node('div',undefined,'detail-layout');const body=node('div');const instructions=node('ol');x.steps.forEach(s=>instructions.append(node('li',s)));const actions=node('div',undefined,'actions');const status=node('p');status.setAttribute('role','status');let isSaved=work.saved.some(s=>s.id===id),isDone=work.completed.some(s=>s.id===id);
  const save=button(isSaved?'Remove from saved':'Save for later',async()=>{await request('/experiences/'+id+'/saved',isSaved?'DELETE':'PUT');isSaved=!isSaved;save.textContent=isSaved?'Remove from saved':'Save for later';status.textContent=isSaved?'Saved to your collection.':'Removed from saved experiences.';});
  const done=button(isDone?'Tried ✓':'We tried it!',async()=>{await request('/experiences/'+id+'/completed','PUT');isDone=true;done.textContent='Tried ✓';status.textContent='Added to your completed experiences.';},'primary');
  const share=node('div',undefined,'share');share.hidden=true;const label=node('label','Shareable experience link');const link=node('input');link.readOnly=true;link.value=location.href;label.append(link);share.append(label,button('Copy link',async()=>{try{await navigator.clipboard.writeText(link.value);status.textContent='Link copied.';}catch{link.focus();link.select();status.textContent='Select and copy this link manually.';}}));actions.append(done,save,button('Reinvent this',async()=>openCreate(x)),button('Share link',async()=>{share.hidden=!share.hidden;if(!share.hidden)link.focus();}));body.append(node('p',meta(x),'eyebrow'),node('h1',x.title),node('p',x.description),videoPanel(x),node('h3','What you need'),node('p',x.materials.join(', ')||'Nothing special'),node('h3','How to do it'),instructions,node('p',x.safety,'notice'),actions,share,status);
  const lineage=node('section',undefined,'lineage');lineage.append(node('h2','Experience DNA'),node('p','Editorial example history. New submissions stay private pending review.'));const ul=node('ul');for(const v of line){const li=node('li');li.append(button(v.title,()=>detail(v.id),'quiet'),node('p',v.change_note||'Original experience'));ul.append(li);}lineage.append(ul);body.append(lineage);layout.append(art(x),body);$('#detail').replaceChildren(back,layout);}
function openCreate(x=null){parent=x?.id||null;show('create');const f=$('#submission');f.reset();$('#create-video-note').textContent='';$('#draft-video').replaceChildren();$('#submit-status').textContent='';$('#create-title').textContent=x?'Reinvent '+x.title+'.':'Make something new.';$('#create-description').textContent=x?'Keep what you love and introduce your own twist. Your version stays private pending review.':'Create an experience for your household. This local pilot saves submissions for review; they aren’t published.';$('#change-label').hidden=!x;f.elements.change_note.required=!!x;if(x){for(const key of ['title','description','category','setting','mood','minutes','min_players','max_players','safety'])f.elements[key].value=x[key];f.elements.title.value='';f.elements.steps.value=x.steps.join('\n');for(const c of f.querySelectorAll('[name=materials]'))c.checked=x.materials.includes(c.value);}}
function formData(form){const f=new FormData(form);return {title:f.get('title'),description:f.get('description'),category:f.get('category'),setting:f.get('setting'),mood:f.get('mood'),minutes:Number(f.get('minutes')),min_players:Number(f.get('min_players')),max_players:Number(f.get('max_players')),materials:f.getAll('materials'),steps:f.get('steps').split('\n').map(s=>s.trim()).filter(Boolean),safety:f.get('safety'),...(parent?{change_note:f.get('change_note')}:{})};}
const createVideoFile=$('#create-video-file'), createVideoConsent=$('#create-video-consent'), createVideoNote=$('#create-video-note');
function checkCreateVideo(){
  const file=createVideoFile.files[0];
  createVideoConsent.required=!!file;
  let error='';
  if(file){try{validateVideo(file,true);}catch(e){error=e.message;}}
  createVideoFile.setCustomValidity(error);
  createVideoNote.textContent=error||(file?file.name+' · ready to attach':'');
}
createVideoFile.addEventListener('change',checkCreateVideo);
$('#submission').addEventListener('reset',()=>{createVideoConsent.required=false;createVideoFile.setCustomValidity('');createVideoNote.textContent='';});
$('#submission').addEventListener('submit',e=>{
  e.preventDefault();const f=e.currentTarget,b=f.querySelector('[type=submit]');
  if(b.disabled)return;
  const file=createVideoFile.files[0],confirmed=createVideoConsent.checked,seq=navigation,source=parent,payload=formData(f);
  guard(async()=>{
    b.disabled=true;const message=$('#submit-status');message.textContent='Saving…';message.className='';
    try{
      if(file)validateVideo(file,confirmed);
      const draft=await request(source?'/experiences/'+source+'/remix':'/experiences','POST',payload);
      let uploadError=null;
      if(file){
        if(seq===navigation)message.textContent='Experience saved. Processing your video…';
        try{await uploadVideo(draft.id,file,confirmed);}catch(error){uploadError=error;}
      }
      if(seq===navigation){
        f.reset();
        message.textContent=uploadError?'Saved for review. Video not saved: '+uploadError.message+' Retry below or in My collection.':file?'Saved for review with your private video. Your experience has not been published.':'Saved for review. Your experience has not been published.';
        if(uploadError)message.className='error';
        const panel=videoPanel(draft);$('#draft-video').replaceChildren(panel);
        if(file)panel.scrollIntoView({block:'nearest'});
      }
    }catch(error){
      if(seq===navigation){message.textContent=error.message;message.className='error';}
    }finally{b.disabled=false;}
  });
});
async function workshop(){const seq=show('workshop');$('#collections').replaceChildren(node('p','Loading collection…'));const data=await request('/workshop');if(seq!==navigation)return;$('#collections').replaceChildren();for(const [key,title] of [['saved','Saved for later'],['completed','Experiences tried'],['pending','Awaiting review']]){const section=node('section',undefined,'collection-section');section.append(node('h2',title));const list=node('div',undefined,'cards');list.append(...data[key].map(x=>card(x,key==='pending')));if(!data[key].length)list.append(node('p',({saved:'Choose Save for later on an activity to keep it here.',completed:'After you play, tap We tried it! to remember it here.',pending:'Activities you create or reinvent stay private here.'})[key],'empty'));section.append(list);$('#collections').append(section);}}
$('#filter').addEventListener('submit',e=>{e.preventDefault();const form=e.currentTarget;const f=new FormData(form);const seq=++navigation;guard(async()=>{const b=form.querySelector('[type=submit]');b.disabled=true;try{const items=await request('/discover','POST',{players:Number(f.get('players')),minutes:Number(f.get('minutes')),setting:f.get('setting'),mood:f.get('mood')||null,materials:f.getAll('materials')});if(seq===navigation){renderCards(items);$('#filter details').open=false;$('#results').scrollIntoView();}}finally{b.disabled=false;}});});
$('#reset').addEventListener('click',resetFilters);
document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>guard(async()=>{if(b.dataset.page==='discover'){show('discover');resetFilters();}else if(b.dataset.page==='create')openCreate();else await workshop();})));
const deepLink=new URLSearchParams(location.search).get('experience');
if(deepLink && /^[a-z0-9-]{1,80}$/.test(deepLink))guard(()=>detail(deepLink));else guard(catalog);
