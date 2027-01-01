import { traveling } from './travel.js';
import { homecomingController } from './homecoming.js';
import { creationGuide } from './creation.js';
import { invitationFor } from './invitations.mjs';
import { total, browseItems, compactAge, directCountLabel } from './browse.mjs';
import { bindHousehold, boundFetch } from './household-context.js';
import { videoPanel, uploadVideo, validateVideo, uploadsEnabled, configureVideoUploads } from './video.js';
import { comparison, familyTree } from './dna.js';
import { preferenceController, suitabilityDetails } from './personalization.js';
const $ = s => document.querySelector(s);
const materials = ['paper','cups','soft ball','chalk','cardboard','pencils'];
const categoryNames = {game:'Physical game',adventure:'Adventure',creative:'Creative challenge',tradition:'Tradition'};
let parent = null, navigation = 0, householdMode = false;
function node(tag, text, cls) { const n=document.createElement(tag); if(text!==undefined)n.textContent=text; if(cls)n.className=cls; return n; }
function button(text, action, cls='secondary') { const b=node('button',text,cls); b.type='button'; b.addEventListener('click',()=>guard(async()=>{b.disabled=true;try{await action();}finally{b.disabled=false;}}));return b; }
async function request(path, method='GET', data) {
  const r=await boundFetch('/api'+path,{method,headers:data===undefined?{}:{'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data)});
  if(!r.ok){const body=await r.json().catch(()=>({}));throw new Error(Array.isArray(body.detail)?body.detail.map(x=>`${x.loc.slice(1).join(' ')}: ${x.msg}`).join('; '):body.detail||`Request failed (${r.status}).`);}
  return r.json();
}
async function guard(fn) { $('#global-error').hidden=true;try{await fn();}catch(e){const err=$('#global-error');err.textContent=e.message||'Something went wrong. Please try again.';err.hidden=false;} }
function show(id,fromCollection=false) {
  document.querySelectorAll('.journey-code').forEach(box=>box.remove());
  navigation++;if(id!=='detail' && location.search) history.replaceState(null,'',location.pathname);document.querySelectorAll('.page').forEach(p=>p.hidden=p.id!==id);document.querySelectorAll('nav button').forEach(b=>{if(b.dataset.page===id||(id==='detail'&&b.dataset.page===(fromCollection?'workshop':'discover'))||(id==='homecoming'&&b.dataset.page==='workshop'))b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});window.scrollTo(0,0);$('#main').focus({preventScroll:true});return navigation; }
for(const id of ['filter-materials','submit-materials','preference-materials']){ for(const m of materials){const l=node('label');const c=node('input');c.type='checkbox';c.name='materials';c.value=m;l.append(c,document.createTextNode(m));$('#'+id).append(l);} }
const illustrations = new Set(["cup-kingdom","seated-kingdom","color-safari","invisible-restaurant","story-circle","paper-city","quiet-gallery","memory-minute","cardboard-world","mirror-makers","shape-switch","secret-signal","paper-paths","cup-code","slow-motion-museum","word-windows","soundless-orchestra","pattern-pass","chalk-islands","friendly-detective","rolling-post-office","folded-worlds","creature-combine","cloud-architects","tiny-theater","pattern-garden","cardboard-constellations","imaginary-invention-lab","make-believe-map","museum-of-lines","make-a-language","shape-stories","texture-trail","window-expedition","shadow-safari","sound-map","tiny-viewfinder","cloud-name-walk","doorway-expedition","alphabet-lookout","nature-patterns","familiar-place-reimagined","future-postcard","opening-gesture","question-cup","season-sketch","weekly-tale","table-flag","kind-idea","tomorrows-quest"]);
const covers = {game:'cup-kingdom', creative:'paper-city', adventure:'color-safari', tradition:'memory-minute'};
const coverChoices = {
  auto:'Automatic','future-postcard':'Postcard','secret-signal':'Signals','sound-map':'Music',
  'story-circle':'Stories','cup-kingdom':'Cups','color-safari':'Outdoors','paper-city':'Paper city','memory-minute':'Memories'
};
function coverFor(x) {
  if(illustrations.has(x.id))return x.id;
  return x.cover!=='auto'&&Object.hasOwn(coverChoices,x.cover)?x.cover:covers[x.category];
}
function art(x) {
  const img = node('img', undefined, 'art');
  img.alt = '';
  img.loading = 'lazy';
  img.decoding = 'async';
  img.src = '/static/art/' + coverFor(x) + '.svg';
  return img;
}
function duration(x){
  return Number.isFinite(total(x))?total(x)+' min total':x.minutes+' min play · setup unknown';
}
function groupSize(x){
  const n=x.min_players===x.max_players?x.min_players:x.min_players+'–'+x.max_players;
  return n+(x.max_players===1?' player':' people');
}
function meta(x){return `${categoryNames[x.category]} · ${x.minutes} min · ${x.min_players}–${x.max_players} people`;}
const reviewLabels={pending:'Awaiting review',needs_changes:'Needs changes',rejected:'Rejected',unpublished:'Unpublished',approved:'Approved'};
function card(x, pending=false, discover=false){
  const el=node('article',undefined,'activity'),content=node('div',undefined,'card-content');
  if (discover) {
    const facts = node('div', undefined, 'facts');
    for (const [key, value] of [['time',duration(x)],['players',groupSize(x)]]) {
      const fact = node('span');
      fact.append($('#preview-'+key).previousElementSibling.cloneNode(true), value);
      facts.append(fact);
    }
    const heading = node('div', undefined, 'card-heading');
    heading.append(node('h3', x.title));
    content.append(heading, node('p', invitationFor(x),'card-description'), facts);
    const chips=node('div',undefined,'card-chips');
    const s=x.suitability;
    const age=node('span',compactAge(s?.age_bands),'card-chip');age.title='Suggested age guidance; check the full activity details.';chips.append(age);
    chips.append(node('span',{indoors:'Indoors', outdoors:'Outdoors', either:'Anywhere'}[x.setting],'card-chip'));
    if(s?.seated)chips.append(node('span','Seated option','card-chip'));
    content.append(chips);

  } else content.append(node('p',meta(x),'meta'),node('h3',x.title),node('p',x.description));
  if(pending){
    const state=x.review_status||'pending',videoBox=node('div');videoBox.hidden=true;
    content.append(node('p',(reviewLabels[state]||state)+(state==='approved'?(x.published?' · In Explore':' · Hidden by ancestor'):' · Not published'),'meta'));
    if(x.review_reason)content.append(node('p','Review note: '+x.review_reason));
    if(uploadsEnabled)content.append(button('Video demonstration',async()=>{videoBox.hidden=!videoBox.hidden;if(!videoBox.hidden&&!videoBox.hasChildNodes())videoBox.append(videoPanel(x));}),videoBox);
    else content.append(videoPanel(x));
    if(['needs_changes','unpublished'].includes(state))content.append(button('Edit and resubmit',async()=>openCreate(x,true)));
    if(state==='approved'&&x.published)content.append(button('View approved experience',()=>detail(x.id),'quiet'));
    if(state!=='approved')content.append(button('Discard draft',async()=>{if(window.confirm('Discard this unpublished experience?')){const seq=navigation;await request('/submissions/'+encodeURIComponent(x.id),'DELETE');if(seq===navigation)await workshop('ideas');}}));
  }else content.append(button('View experience →',()=>detail(x.id),'view'));
  if (discover) {
    const open = content.querySelector('.view');
    open.setAttribute('aria-label','View experience '+x.title);
    open.dataset.openId=x.id;
    open.textContent = '→';
    content.querySelector('.card-heading').append(open);
    const count = directCountLabel(directCounts.get(x.id));
    if (count) content.append(node('p', count, 'reinvention-note'));
    el.append(makeSaveButton(x,true,$('#browse-status')));
  }
  el.append(art(x),content);return el;
}

let pool = [], visible = [], category = '', collection='', advancedActive=false, hasCatalog=false, surpriseEligible=null;
let savedIds=new Set(), directCounts=new Map(), savedReady=false, summarySerial=0, saveEpoch=0;
const saving=new Set();

function syncSaveButtons(){
  for(const b of document.querySelectorAll('[data-save-id]')){
    const id=b.dataset.saveId, title=b.dataset.saveTitle, active=savedIds.has(id);
    b.disabled=!savedReady||saving.has(id);
    if(b.classList.contains('quick-save')){
      b.setAttribute('aria-pressed',String(active));
      b.setAttribute('aria-label','Save '+title);
      b.title=active?'Remove '+title+' from saved':'Save '+title;
    }else b.textContent=active?'Remove from saved':'Save for later';
  }
}
function makeSaveButton(x,quick,status){
  const b=node('button',quick?undefined:'Save for later',quick?'quick-save':'secondary');
  b.type='button';b.dataset.saveId=x.id;b.dataset.saveTitle=x.title;b.disabled=true;
  if(quick){
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
    const path=document.createElementNS(svg.namespaceURI,'path');path.setAttribute('d','M6 4h12v17l-6-4-6 4z');svg.append(path);b.append(svg);
  }
  b.addEventListener('click',()=>guard(async()=>{
    if(!savedReady||saving.has(x.id))return;
    const next=!savedIds.has(x.id);
    saving.add(x.id);saveEpoch++;syncSaveButtons();
    try{
      const result=await request('/experiences/'+encodeURIComponent(x.id)+'/saved',next?'PUT':'DELETE');
      if(result.saved!==next)throw Error('Save could not be confirmed. Refresh Discover and retry.');
      if(next)savedIds.add(x.id);else savedIds.delete(x.id);
      status.textContent=next?x.title+' saved to your collection.':x.title+' removed from saved experiences.';
    }catch(error){
      status.textContent=error.message||'Could not update saved experiences. Try again.';
      throw error;
    }finally{saving.delete(x.id);saveEpoch++;syncSaveButtons();}
  }));
  return b;
}
async function refreshSummary(){
  const serial=++summarySerial,epoch=saveEpoch;
  try{
    const data=await request('/discovery/summary');
    if(serial!==summarySerial)return;
    directCounts=new Map(Object.entries(data.reinventions));
    if(epoch===saveEpoch&&!saving.size){savedIds=new Set(data.saved_ids);savedReady=true;}
  }catch(error){
    if(serial===summarySerial){savedReady=false;directCounts=new Map();$('#browse-status').textContent='Saved experiences could not load. Refresh Discover to retry.';}
  }finally{syncSaveButtons();}
}
const surpriseChoices=()=>visible.filter(x=>surpriseEligible===null||surpriseEligible.has(x.id));
let daily=null,pickId=null,applied=[];
const personalization=preferenceController({request,onChange:(ids,next)=>{
  surpriseEligible=ids;
  daily=next;
  renderCards(pool);
}});
function constraints(){
  const list=[...applied];
  if(category)list.push(categoryNames[category]);
  if(collection)list.push(document.querySelector('[data-collection="'+collection+'"] strong').textContent);
  const term=$('#activity-search').value.trim();
  if(term)list.push('“'+term+'”');
  return list.join(' · ');
}
function showPick(){
  const pick=$('#today-pick'),open=$('#open-pick');
  pickId=null;
  open.disabled=true;
  if(householdMode&&!daily)return;
  const filtered=Boolean(constraints());
  const choices=surpriseChoices();
  let x;
  if(filtered)x=choices[0];
  else if(householdMode)x=daily.recommendation?.experience;
  else{
    const editorial=choices.filter(item=>illustrations.has(item.id)&&Number.isFinite(total(item)));
    if(editorial.length)x=editorial[Math.floor(Date.now()/86400000)%editorial.length];
    else x=choices[0];
  }
  pick.replaceChildren();
  if(!x){
    const prefs=daily?.preferences;
    const limits=prefs?[prefs.players+' people',prefs.max_minutes+' min total',prefs.setting,
      prefs.materials.join(', ')||'No materials',prefs.max_prep_minutes+' min setup max',
      ...prefs.age_bands,prefs.seated_only?'Seated option':''].filter(Boolean).join(' · '):'';
    pick.append(node('h1','No experience matches'),node('p',[constraints(),limits].filter(Boolean).join(' · ')),
      node('p',prefs?'Adjust your search or edit Household defaults.':'Adjust your search or clear filters.'));
    return;
  }
  pickId=x.id;
  open.disabled=false;
  const image=art(x);image.loading='eager';
  const info=node('div',undefined,'pick-info');
  info.append(node('p',filtered?'FOR TODAY':daily?.preferences?'PICKED FOR YOUR HOUSEHOLD':'EDITORIAL PICK','eyebrow'),
    node('p',x.title,'pick-name'),node('p',invitationFor(x),'pick-invitation'),
    node('p',duration(x)+' · '+groupSize(x)+(x.suitability?.seated?' · Seated option':''),'pick-facts'),
    node('p',x.materials.length?'Gather '+x.materials.join(', '):'No materials needed','pick-kit'));
  if(!filtered&&daily?.preferences){
    const why=node('details',undefined,'pick-why');
    why.append(node('summary','Why this pick?'));
    for(const reason of daily.recommendation.reasons)why.append(node('p',reason));
    info.append(why);
  }
  pick.append(image,info);
}
$('#open-pick').addEventListener('click',()=>{if(pickId)guard(()=>detail(pickId,null,$('#open-pick')));});
function adjust(open){
  $('#for-today').hidden=!open;
  $('#adjust').setAttribute('aria-expanded',String(open));
  if(open)$('#filter').elements.players.focus();
}
$('#adjust').addEventListener('click',()=>adjust($('#for-today').hidden));
const tabs = document.querySelectorAll('[data-category]');
function renderCards(items) {
  pool = items;
  const term = $('#activity-search').value.trim();
  const sort=$('#browse-sort').value;
  const rank=new Map([...(surpriseEligible||[])].map((id,i)=>[id,i]));
  visible=browseItems(items,{category,collection,term,sort,rank});
  for (const tab of tabs) tab.setAttribute('aria-pressed', String(tab.dataset.category === category));
  for(const b of document.querySelectorAll('[data-collection]'))b.setAttribute('aria-pressed',String(b.dataset.collection===collection));
  $('#reset').textContent=category||collection||term||advancedActive||sort!=='catalog'?'Clear filters':'See all';
  $('#surprise').disabled = !surpriseChoices().length;
  showPick();
  $('#cards').replaceChildren(...visible.map(x => card(x, false, true)));
  syncSaveButtons();
  $('#result-count').textContent = String(visible.length);
  if (!visible.length) {
    const empty = node('div', undefined, 'empty');
    empty.append(node('p','No matches. '+constraints()),button('Change today’s filters',()=>adjust(true)));
    $('#cards').append(empty);
  }
}
for (const tab of tabs) tab.addEventListener('click', () => {
  category = tab.dataset.category;
  renderCards(pool);
});
$('#activity-search').addEventListener('input', () => renderCards(pool));
$('#browse-sort').addEventListener('change',()=>renderCards(pool));
for(const b of document.querySelectorAll('[data-collection]'))b.addEventListener('click',()=>{collection=collection===b.dataset.collection?'':b.dataset.collection;renderCards(pool);});
$('#surprise').addEventListener('click', () => {
  const all=surpriseChoices();
  const choices=all.length>1?all.filter(x=>x.id!==pickId):all;
  if (choices.length) guard(() => detail(choices[Math.floor(Math.random()*choices.length)].id,null,$('#surprise')));
});
function resetFilters() {
  ++navigation;
  applied=[];adjust(false);
  category = '';collection='';advancedActive=false;hasCatalog=false;
  $('#browse-sort').value='catalog';
  $('#activity-search').value = '';
  $('#browse-status').textContent='';
  $('#filter').reset();
  $('#materials-picker summary').textContent = 'Materials';
  $('#materials-picker').open = false;
  $('#filter .suitability-filter').open=false;
  guard(async()=>{await catalog();if(householdMode)await personalization.refresh();});
}
document.addEventListener('click', e => {
  if (!e.target.closest('#materials-picker')) $('#materials-picker').open = false;
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && $('#materials-picker').open) {
    $('#materials-picker').open = false;
    $('#materials-picker summary').focus();
  }
});
$('#filter-materials').addEventListener('change', () => {
  const count = document.querySelectorAll('#filter-materials :checked').length;
  $('#materials-picker summary').textContent = count ? 'Materials ('+count+')' : 'Materials';
});
async function catalog(){const seq=navigation;const [data]=await Promise.all([request('/experiences'),refreshSummary()]);if(seq===navigation){hasCatalog=true;renderCards(data);if(householdMode)await homecomings.refreshBanner();}}
async function detail(id,origin,trigger){
  if(!origin && householdMode && !$('#workshop').hidden){
    const section=collectionSection;
    origin={label:collectionLabels[section],back:()=>workshop(section)};
  }
  const seq=show('detail',Boolean(origin)),epoch=saveEpoch;$('#detail').replaceChildren(node('p','Loading experience…'));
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
  if(epoch===saveEpoch&&!saving.size){savedIds=new Set(work.saved.map(s=>s.id));savedReady=true;}
  history.replaceState(null,'',location.pathname+'?experience='+encodeURIComponent(id));
  const back=origin?button('Back to '+origin.label,origin.back,'quiet'):button('← Back to discovery',async()=>{show('discover');const current=navigation;if(!hasCatalog)await catalog();else{await refreshSummary();if(current===navigation)renderCards(pool);}if(current!==navigation)return;if(householdMode){await personalization.refresh();if(current===navigation)await homecomings.refreshBanner();}if(current!==navigation)return;if(trigger&&!trigger.disabled){trigger.focus();return;}const target=[...document.querySelectorAll('[data-open-id]')].find(b=>b.dataset.openId===id);if(target)target.focus();else $('#results').scrollIntoView();},'quiet');
  if(origin)back.classList.add('return-to-story');
  const layout=node('div',undefined,'detail-layout');const body=node('div');const instructions=node('ol');x.steps.forEach(s=>instructions.append(node('li',s)));const actions=node('div',undefined,'actions');const status=node('p');status.setAttribute('role','status');let isDone=work.completed.some(s=>s.id===id);
  const turn=work.turns?.find(t=>t.parent===id);
  const save=makeSaveButton(x,false,status);
  const ready=node('section',undefined,'ready');
  ready.append(node('h2','Ready to play'),node('h3','What you need'),node('p',x.materials.join(', ')||'Nothing special'),
    node('p',x.safety,'notice'),node('h3','How to play'),instructions);
  const memory=node('aside',undefined,'last-note');
  memory.hidden=true;
  function showNote(text){
    if(!text)return;
    memory.replaceChildren(node('strong','Your last private note'),node('p',text));
    memory.hidden=false;
  }
  if(householdMode){
    request('/experiences/'+encodeURIComponent(id)+'/last-note').then(result=>{
      if(seq===navigation&&memory.hidden)showNote(result.reflection);
    }).catch(()=>{if(seq===navigation&&memory.hidden){
      memory.textContent='Your previous note could not load. Reopen the activity to retry.';
      memory.hidden=false;
    }});
  }
  const overview=node('div',undefined,'play-overview');
  const title=node('div');
  title.append(node('p',duration(x)+' · '+groupSize(x),'eyebrow'),node('h1',x.title));
  overview.append(art(x),title,node('p',x.description),memory);
  body.append(ready);
  const quick=node('div');
  let canCapture=householdMode&&(!turn||turn.played);
  const reinvent=button(turn?'Reinvent for this journey':householdMode?'Did you change a rule?':'Reinvent this',async()=>{
    if(turn?.draft)return guide.landing();
    if(canCapture){
      if(!quick.firstChild)quick.append(guide.capture(x,turn,()=>seq===navigation,()=>workshop('journeys')));
      reinvent.hidden=true;
      quick.hidden=false;
      quick.scrollIntoView({block:'center'});
      quick.querySelector('textarea,button')?.focus();
      return;
    }
    if(turn&&!turn.played){status.textContent='Log a completed play session first.';body.querySelector('.play-choices button').focus();return;}
    const source=await request('/local/experiences/'+encodeURIComponent(id)+'/origin');
    if(seq===navigation)openCreate(x,false,source,null,turn?.id);
  });
  if(householdMode){
    body.append(playForm(id,x.title,turn,(reflection,completed)=>{
      showNote(reflection);
      if(!completed)return;
      status.textContent='';
      canCapture=true;
      if(!turn){
        if(!quick.firstChild)quick.append(guide.capture(x,null,()=>seq===navigation,()=>workshop('journeys')));
        reinvent.hidden=true;
        return;
      }
      reinvent.textContent=turn.draft?'Open private drafts':'We changed something';
      reinvent.className='primary';
    }));
  }else{
    const done=button(isDone?'Tried ✓':'We tried it!',async()=>{
      await request('/experiences/'+id+'/completed','PUT');
      isDone=true;done.textContent='Tried ✓';status.textContent='Added to your completed experiences.';
    },'primary');
    actions.append(done);
  }
  const share=node('div',undefined,'share');share.hidden=true;const label=node('label','Shareable experience link');const link=node('input');link.readOnly=true;link.value=location.href;label.append(link);share.append(node('p','Only people using this installation can open this activity. Your journal stays private.'),label,button('Copy link',async()=>{try{await navigator.clipboard.writeText(link.value);status.textContent='Link copied.';}catch{link.focus();link.select();status.textContent='Select and copy this link manually.';}}));
  if(turn?.draft)reinvent.textContent='Open private drafts';
  actions.append(reinvent,save,button('Share link',async()=>{share.hidden=!share.hidden;if(!share.hidden)link.focus();}));
  const videoArea=node('div');
  overview.append(suitabilityDetails(x));
  body.append(quick,actions,share,status);
  if(householdMode && work.published.some(item=>item.id===id)) body.append(trips.startPanel(x));
  body.append(videoArea);
  const lineage=node('details',undefined,'lineage');lineage.append(node('summary','Experience DNA'),node('p','Original activities and approved remixes. Unreviewed submissions stay private.'));lineage.append(familyTree(line,id,selected=>guard(()=>detail(selected,origin))));body.append(lineage);layout.append(overview,body);$('#detail').replaceChildren(back,layout);syncSaveButtons();
  if(!x.parent_id){videoArea.append(videoPanel(x));return;}
  videoArea.append(node('p','Loading source and reinvention…','dna-muted'));
  try{
    const context=await request('/local/experiences/'+encodeURIComponent(id)+'/origin');
    if(seq!==navigation)return;
    const source=context.origin;
    const clipUrl=(experience,clip)=>clip?'/api/local/videos/'+encodeURIComponent(experience)+'/content?version_id='+encodeURIComponent(clip.version_id):null;
    videoArea.replaceChildren(comparison(x,source,context.clip,{showMedia:uploadsEnabled||Boolean(source?.clip||context.clip),sourceUrl:clipUrl(source?.parent_id,source?.clip),remixUrl:clipUrl(id,context.clip),onSource:selected=>guard(()=>detail(selected,origin))}));
  }catch(error){
    if(seq!==navigation)return;
    const original=line.find(v=>v.id===x.parent_id);
    videoArea.replaceChildren(node('p','Reinvented from: '+(original?.title||'Source unavailable')),node('p',x.change_note||''),node('p','Comparison could not load. Refresh to retry.','dna-muted'),videoPanel(x));
  }
}
function playForm(id,title,turn,onSaved){
  const section=node('section',undefined,'after-play');
  const form=node('form',undefined,'play-form');
  const choices=node('div',undefined,'actions play-choices');
  let key=crypto.randomUUID(),busy=false,outcome;
  form.hidden=true;
  const message=node('p');message.id='play-status';message.setAttribute('role','status');
  for(const [value,label] of [['completed','Played it'],['stopped','Stopped early']]){
    const choice=button(label,()=>{
      if(busy)return;
      outcome=value;
      for(const other of choices.children)other.setAttribute('aria-pressed',String(other===choice));
      form.hidden=false;
      shareOption.hidden=!turn || value!=='completed';
      if(shareOption.hidden)shareCheck.checked=false;
      message.textContent='';
      reflection.focus();
    },value==='completed'?'primary':'secondary');
    choice.setAttribute('aria-pressed','false');
    choices.append(choice);
  }
  form.append(node('p','Save this round of '+title+' to your private household journal.'));
  const reflectionLabel=node('label','Reflection (optional)'),reflection=node('textarea');
  reflection.maxLength=300;reflection.rows=3;reflection.placeholder='What worked? Would you play again? No identifying details.';
  reflectionLabel.append(reflection);
  const submit=node('button','Save play session','primary');submit.type='submit';
  const shareOption=node('div'),shareLabel=node('label',undefined,'play-share-label'),shareCheck=node('input');
  shareCheck.type='checkbox';
  shareLabel.append(shareCheck,'Let the other family know we played');
  shareOption.append(shareLabel,node('small','Families on this journey can see that it was played. Your name and reflection stay private.'));
  shareOption.hidden=true;
  form.append(reflectionLabel,shareOption,submit);
  const shareStatus=node('div');
  shareStatus.setAttribute('role','status');
  async function shareMilestone(){
    shareStatus.textContent='Sharing the play milestone…';
    try{
      await request('/household/journeys/'+encodeURIComponent(turn.id)+'/share-play','POST',{revision:turn.revision});
      shareStatus.textContent='The other family can now see that you played.';
    }catch(error){
      shareStatus.replaceChildren(node('p','Your play is saved. Sharing the milestone could not be confirmed. '+error.message),
        button('Retry sharing milestone',shareMilestone,'secondary'));
    }
  }
  section.append(node('h2','After you play'),choices,form,message,shareStatus);
  form.addEventListener('submit',async e=>{
    e.preventDefault();
    if(busy||!outcome)return;
    const payload={id:key,outcome,reflection:reflection.value};
    const shouldShare=turn && outcome==='completed' && shareCheck.checked;
    busy=true;submit.disabled=true;reflection.disabled=true;shareCheck.disabled=true;
    for(const choice of choices.children)choice.disabled=true;
    message.textContent='Saving session…';
    try{
      const saved=await request('/experiences/'+encodeURIComponent(id)+'/plays','POST',payload);
      key=crypto.randomUUID();form.reset();form.hidden=true;outcome=null;
      for(const choice of choices.children)choice.setAttribute('aria-pressed','false');
      message.textContent='Play session saved to your private journal.';
      const completed=payload.outcome==='completed';
      if(turn&&completed){turn.played=true;message.textContent+=' Ready to reinvent for this journey.';}
      else if(completed)message.textContent+=' You made time to play together.';
      onSaved(saved.reflection,completed);
      message.tabIndex=-1;message.focus();
      if(shouldShare)await shareMilestone();
    }catch(error){message.textContent=error.message+' Retry the same session to avoid duplicate records.';}
    finally{
      busy=false;submit.disabled=false;reflection.disabled=false;shareCheck.disabled=false;
      for(const choice of choices.children)choice.disabled=false;
    }
  });
  return section;
}
function journalPanel(data){
  const section=node('section',undefined,'journal-panel');section.setAttribute('aria-label','Private experience journal');
  section.append(node('h2','Experience journal'),node('p','Play sessions and notes, private to your household.','journal-muted'));
  const summary=node('div',undefined,'journal-summary');
  for(const [label,value] of [['Sessions',data.stats.sessions],['Completed',data.stats.completed],['Active days (UTC)',data.stats.completed_days]]){
    const cell=node('div');cell.append(node('strong',String(value)),node('p',label,'journal-muted'));summary.append(cell);
  }
  section.append(summary);
  if(!data.entries.length)section.append(node('p','No sessions yet. Choose Played it or Stopped early after trying an activity.','empty'));
  for(const entry of data.entries){
    const card=node('article',undefined,'journal-entry');
    card.append(node('h3',entry.title),node('p',(entry.outcome==='completed'?'Completed':'Stopped')+' · '+new Date(entry.created_at).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}),'journal-muted'));
    if(entry.reflection)card.append(node('p',entry.reflection));
    if(entry.available)card.append(button('View activity',()=>detail(entry.experience_id),'quiet'));
    section.append(card);
  }
  if(data.entries.length===50)section.append(node('p','Showing the 50 most recent sessions.','journal-muted'));
  return section;
}
const editor = $('#submission');
for(const [key,label] of Object.entries(coverChoices)){
  const tile=node('label'),radio=node('input');
  radio.type='radio';radio.name='cover';radio.value=key;radio.defaultChecked=key==='auto';
  tile.append(radio,art({id:key,category:'game'}),node('span',label));
  $('#cover-picker').append(tile);
}
let savedDraft = null, videoNeedsRetry = false, creationBusy = false, revisionDraft = null, remixSource = null;
const wideWorkshop = matchMedia('(min-width: 901px)');
function setPreviewLayout() {
  $('#card-preview').open = wideWorkshop.matches;
}
wideWorkshop.addEventListener('change', setPreviewLayout);

function updatePreview() {
  const fields = editor.elements;
  const category = fields.category.value;
  const low = fields.min_players.valueAsNumber;
  const high = fields.max_players.valueAsNumber;
  const validRange = low <= high && low >= 1 && high <= 20;
  fields.max_players.setCustomValidity(low > high ? 'Choose at least as many players as the minimum.' : '');
  const steps = fields.steps.value.split('\n').map(line => line.trim()).filter(Boolean);
  const validSteps = steps.length >= 2 && steps.length <= 8 && steps.every(step => step.length >= 5 && step.length <= 220);
  fields.steps.setCustomValidity(validSteps ? '' : 'Enter 2 to 8 steps, each 5 to 220 characters long, one per line.');
  for (const key of ['title','description']) {
    const input = fields[key];
    $('#'+key+'-count').textContent = input.value.length+' / '+input.maxLength;
  }
  const cover = '/static/art/'+coverFor({category,cover:fields.cover.value})+'.svg';
  $('#cover-name').textContent=coverChoices[fields.cover.value]||'Automatic';
  $('#cover-picker img').src='/static/art/'+covers[category]+'.svg';
  if ($('#preview-art').getAttribute('src') !== cover) $('#preview-art').src = cover;
  $('#preview-category').textContent = categoryNames[category];
  $('#preview-title').textContent = fields.title.value.trim() || 'Your experience name';
  $('#preview-description').textContent = fields.description.value.trim() || 'Your description will appear here as you write.';
  $('#preview-time').textContent = fields.minutes.value ? fields.minutes.value+' min' : 'Time';
  $('#preview-players').textContent = validRange ?
    (low === high ? low : low+'–'+high)+(high === 1 ? ' player' : ' players') : 'Players';
  $('#preview-place').textContent = fields.setting.selectedOptions[0].text;
  const kit = [...editor.querySelectorAll('[name=materials]:checked')].map(input => input.value);
  $('#preview-kit').hidden = !kit.length;
  $('#preview-kit').textContent = 'Bring '+kit.join(', ')+'.';
}
editor.addEventListener('input', e=>{
  updatePreview();
  if (e.target.name) $('#retested').checked=false;
});
editor.addEventListener('reset', () => queueMicrotask(updatePreview));

const guide=creationGuide({request,editor,node,button,art,show,openCreate,formData,updatePreview});
function openCreate(x=null, revising=false, sourceContext=null, draft=null, journey=null) {
  if (creationBusy) return;
  savedDraft = null;
  videoNeedsRetry = false;
  revisionDraft = revising ? x : null;
  remixSource = sourceContext;
  parent = revising ? x.parent_id : x?.id || null;
  show('create');
  editor.querySelector('.cover-field').open=false;
  if (!x) history.replaceState(null, '', location.pathname+'?create');
  editor.reset();
  editor.querySelector('.creator-suitability').open=false;
  syncCreationControls();
  setPreviewLayout();
  $('#draft-video').replaceChildren();
  $('#submit-status').textContent = '';
  const sourceNotice=$('#remix-source');
  sourceNotice.hidden=!parent;
  sourceNotice.replaceChildren();
  if(parent){
    sourceNotice.append(node('p','REINVENTION','eyebrow'),node('h3',revising?'Original relationship preserved':'Reinventing '+x.title));
    sourceNotice.append(node('p',revising?'Your recorded source will not change when you resubmit.':sourceContext?.clip?'This submission references the current source video version. If it is your private recording, this exact clip may be inspected by the moderator reviewing your remix.':'This source has no video right now. Your remix will reference the activity itself.','dna-muted'));
  }
  $('#create-title').textContent = revising ? 'Revise your experience.' : x ? 'Reinvent '+x.title+'.' : 'Make something new.';
  $('#create-description').textContent = revising ? 'Review note: '+(x.review_reason||'Update your activity before resubmitting.') : x ? 'Give this activity a new name and tell us what you changed.' : 'Turn a family favorite into an activity others can try.';
  $('#change-label').hidden = !parent;
  editor.elements.change_note.required = !!parent;
  if (x) {
    editor.elements.cover.value=x.cover||'auto';
    if(revising){editor.elements.title.value=x.title;editor.elements.change_note.value=x.change_note||'';}
    for (const key of ['description','category','setting','mood','minutes','min_players','max_players','safety']) {
      editor.elements[key].value = x[key];
    }
    editor.elements.steps.value = x.steps.join('\n');
    for (const c of editor.querySelectorAll('[name=materials]')) c.checked = x.materials.includes(c.value);
    if(revising&&x.suitability){const s=x.suitability;for(const c of editor.querySelectorAll('[name=suitability_age]'))c.checked=s.age_bands.includes(c.value);editor.elements.suitability_prep.value=s.prep_minutes;editor.elements.suitability_seated.checked=s.seated;editor.elements.suitability_adaptation.value=s.adaptation;editor.querySelector('.creator-suitability').open=true;}
    else editor.querySelector('.creator-suitability').open=false;
  }
  updatePreview();
  $('#retested').required=!!revisionDraft?.guided;
  $('#retest-label').hidden=!revisionDraft?.guided;
  guide.begin(householdMode && !revising,revising ? null : x,sourceContext,draft,journey);
}
function formData(form){const f=new FormData(form);const ages=f.getAll('suitability_age'),prep=f.get('suitability_prep'),seated=f.has('suitability_seated'),adaptation=f.get('suitability_adaptation').trim();const suitability=ages.length||prep!==''||seated||adaptation?{age_bands:ages,prep_minutes:prep===''?null:Number(prep),seated,adaptation}:null;return {suitability,cover:f.get('cover')||'auto',title:f.get('title'),description:f.get('description'),category:f.get('category'),setting:f.get('setting'),mood:f.get('mood'),minutes:Number(f.get('minutes')),min_players:Number(f.get('min_players')),max_players:Number(f.get('max_players')),materials:f.getAll('materials'),steps:f.get('steps').split('\n').map(s=>s.trim()).filter(Boolean),safety:f.get('safety'),...(parent?{change_note:f.get('change_note')}:{})};}
const createVideoFile=$('#create-video-file'), createVideoConsent=$('#create-video-consent'), createVideoNote=$('#create-video-note');
function checkCreateVideo(){
  const file=createVideoFile.files[0];
  $('#clear-video').hidden = !file;
  createVideoConsent.checked = false;
  createVideoConsent.required=!!file;
  let error='';
  if(file){try{validateVideo(file,true);}catch(e){error=e.message;}}
  createVideoFile.setCustomValidity(error);
  createVideoNote.textContent=error||(file?file.name+' · ready to attach':'');
  syncCreationControls();
}
createVideoFile.addEventListener('change',checkCreateVideo);
$('#clear-video').addEventListener('click', () => {
  createVideoFile.value = '';
  checkCreateVideo();
  createVideoFile.focus();
});
$('#submission').addEventListener('reset',()=>{$('#clear-video').hidden=true;createVideoConsent.required=false;createVideoFile.setCustomValidity('');createVideoNote.textContent='';});
// The text submission and its optional clip have separate server lifecycles.
// Keep the submitted form as a receipt; a video retry must never POST another draft.
function syncCreationControls() {
  const finished = !!savedDraft && !videoNeedsRetry;
  for (const control of editor.querySelectorAll('input, textarea, select')) {
    const isVideo = control === createVideoFile || control === createVideoConsent;
    control.disabled = (isVideo && !uploadsEnabled) || creationBusy || (!!savedDraft && (!isVideo || finished));
  }
  $('#clear-video').disabled = creationBusy || finished;
  const submit = editor.querySelector('[type=submit]');
  submit.hidden = finished;
  submit.disabled = creationBusy || (!!savedDraft && videoNeedsRetry && !createVideoFile.files.length);
  submit.textContent = creationBusy ? 'Saving…' : videoNeedsRetry ? 'Retry video upload' : 'Submit for review →';
  guide.sync(creationBusy,finished);
  $('#start-another').hidden = !savedDraft;
  $('#start-another').disabled = creationBusy;
  $('#view-submission').hidden = !savedDraft;
  $('#view-submission').disabled = creationBusy;
  for (const button of document.querySelectorAll('nav button')) button.disabled = creationBusy;
}
$('#start-another').addEventListener('click',()=>openCreate());
$('#view-submission').addEventListener('click',()=>guard(()=>workshop('ideas')));
$('#submission').addEventListener('submit',e=>{
  e.preventDefault();
  if(creationBusy || (savedDraft && !videoNeedsRetry))return;
  if(!guide.advance())return;
  const f=e.currentTarget;
  const file=uploadsEnabled ? createVideoFile.files[0] : null,confirmed=createVideoConsent.checked;
  const seq=navigation,source=parent,revision=revisionDraft;
  // Read the editable fields before disabling them; retries do not use FormData.
  const payload=savedDraft ? null : formData(f);
  if(payload&&source&&!revision&&remixSource)payload.source_token=remixSource.source_token;
  guard(async()=>{
    creationBusy=true;syncCreationControls();
    const message=$('#submit-status');message.textContent='Saving…';message.className='';
    try{
      if(file)validateVideo(file,confirmed);
      if(videoNeedsRetry && !file)throw new Error('Choose a video to retry, or open My collection to keep the saved experience without one.');
      if(!savedDraft){
        savedDraft=guide.editing?await guide.submit():revision?await request('/submissions/'+encodeURIComponent(revision.id),'PUT',{version:revision.review_version,experience:payload,retested:$('#retested').checked}):await request(source?'/experiences/'+source+'/remix':'/experiences','POST',payload);
      }
      if(file){
        videoNeedsRetry=true;
        if(seq===navigation)message.textContent='Experience saved. Processing your video…';
        await uploadVideo(savedDraft.id,file,confirmed);
      }
      videoNeedsRetry=false;
      if(seq===navigation){
        message.textContent=file?'Saved for review with your private video. Your experience has not been published.':'Saved for review. Your experience has not been published.';
        $('#draft-video').replaceChildren(videoPanel(savedDraft));
        // No reset: preserve every field and the live preview until explicitly starting another.
        message.focus({preventScroll:true});
      }
    }catch(error){
      if(seq===navigation){
        message.textContent=savedDraft?'Saved for review. Video not saved: '+error.message+' Your details are safe. Retry the video upload or view My collection.':error.message;
        message.className='error';
      }
    }finally{
      creationBusy=false;syncCreationControls();
    }
  });
});
const homecomings=homecomingController({request,node,button,art,show,detail,workshop:()=>workshop('homecomings'),myIdeas:()=>workshop('ideas'),current:()=>navigation});
document.addEventListener('visibilitychange',()=>{
  if(document.visibilityState==='visible' && householdMode && $('#discover')?.hidden===false){
    void homecomings.refreshBanner();
  }
});
const trips=traveling({request,node,button,art,detail,workshop:()=>workshop('journeys'),openIdeas:()=>workshop('ideas'),openCreate,guide,
  current:()=>navigation});
let collectionSection='journeys';
const collectionLabels={journeys:'Journeys',homecomings:'Homecomings',library:'Library',ideas:'My ideas'};
function shelf(data,key,title){
  const section=node('section',undefined,'collection-section');
  section.append(node('h2',title));
  const list=node('div',undefined,'cards');
  list.append(...data[key].map(x=>card(x,key==='pending'||key==='published')));
  if(!data[key].length&&householdMode&&['saved','completed'].includes(key)){
    const empty=node('div',undefined,'library-empty');
    const saved=key==='saved';
    empty.append(node('p',saved?'Bookmark an activity for your next adventure.':'After you play, log a completed session to keep the activity here.'),
      button(saved?'Discover activities':'Find something to try',()=>{show('discover');resetFilters();},saved?'primary':'secondary'));
    list.append(empty);
  }else if(!data[key].length)list.append(node('p',({saved:'Choose Save for later on an activity to keep it here.',completed:'After you play, tap We tried it! to remember it here.',pending:'Activities you create or reinvent stay private here until approved.',published:'Approved activities appear here after moderation.'})[key],'empty'));
  section.append(list);
  return section;
}
async function workshop(selected){
  if(typeof selected==='string'&&Object.hasOwn(collectionLabels,selected))collectionSection=selected;
  const seq=show('workshop'),root=$('#collections');
  root.replaceChildren(node('p','Loading collection…'));
  const data=await request('/workshop');
  if(seq!==navigation)return;
  root.replaceChildren();
  if(!householdMode){
    // Preserve the legacy shared-workspace interface and its existing tests.
    for(const [key,title] of [['saved','Saved for later'],['completed','Experiences tried'],['pending','Awaiting review'],['published','Approved submissions']])root.append(shelf(data,key,title));
    return;
  }
  const group=node('div',undefined,'collection-switcher');
  group.setAttribute('role','group');
  group.setAttribute('aria-label','Collection sections');
  const panel=node('section',undefined,'collection-content');
  panel.id='collection-content';
  const controls=new Map();
  async function select(key){
    // Changing a section is navigation, including for actions that began in the old view.
    collectionSection=key;
    const token=++navigation;
    for(const [name,control] of controls)control.setAttribute('aria-pressed',String(name===key));
    panel.setAttribute('aria-label',collectionLabels[key]);
    panel.replaceChildren();
    if(key==='journeys'){panel.append(trips.collection());return;}
    if(key==='homecomings'){panel.append(homecomings.collection());return;}
    if(key==='ideas'){
      const drafts=node('section',undefined,'collection-drafts');
      drafts.append(node('h2','Ideas in the making'),node('p','Keep creating, at your own pace.'),button('Open private drafts',guide.landing,'primary'));
      panel.append(drafts,shelf(data,'pending','Awaiting review'),shelf(data,'published','Approved submissions'));
      return;
    }
    const library=node('div',undefined,'household-library');
    const shelves=node('div',undefined,'library-shelves');
    const journal=node('div',undefined,'library-memories');
    journal.tabIndex=-1;
    const jump=button('Jump to journal',()=>{journal.focus();journal.scrollIntoView({block:'start'});},'quiet journal-jump');
    shelves.append(jump,shelf(data,'saved','Saved for later'),shelf(data,'completed','Experiences tried'));
    library.append(shelves,journal);
    panel.append(library);
    async function loadJournal(){
      journal.replaceChildren(node('p','Loading your play journal…'));
      try{
        const result=await request('/plays');
        if(token===navigation&&journal.isConnected&&!panel.closest('[hidden]'))journal.replaceChildren(journalPanel(result));
      }catch(error){
        if(token===navigation&&journal.isConnected&&!panel.closest('[hidden]'))journal.replaceChildren(node('p',error.message),button('Retry journal',loadJournal));
      }
    }
    await loadJournal();
  }
  for(const [key,label] of Object.entries(collectionLabels)){
    const control=node('button',label,'collection-tab');
    control.type='button';
    control.addEventListener('click',()=>{if(collectionSection!==key)void guard(()=>select(key));});
    control.setAttribute('aria-controls',panel.id);
    controls.set(key,control);group.append(control);
  }
  root.append(group,panel);
  await select(collectionSection);
}
$('#filter').addEventListener('submit',e=>{e.preventDefault();const form=e.currentTarget;const f=new FormData(form);const seq=++navigation;guard(async()=>{const b=form.querySelector('[type=submit]');b.disabled=true;try{const items=await request('/discover','POST',{players:Number(f.get('players')),minutes:Number(f.get('minutes')),setting:f.get('setting'),mood:f.get('mood')||null,materials:f.getAll('materials'),age_band:f.get('age_band')||null,max_prep_minutes:f.get('max_prep_minutes')===''?null:Number(f.get('max_prep_minutes')),seated_only:f.has('seated_only')});if(seq===navigation){await refreshSummary();if(seq!==navigation)return;advancedActive=true;hasCatalog=true;
    applied=[f.get('players')==='1'?'1 person':f.get('players')+' people',f.get('minutes')+' min total',
      f.get('setting'),f.get('mood'),f.getAll('materials').join(', ')||'No materials',f.get('age_band'),
      f.get('max_prep_minutes')?f.get('max_prep_minutes')+' min setup max':'',f.has('seated_only')?'Seated option':''].filter(Boolean);
    renderCards(items.filter(x=>total(x)<=Number(f.get('minutes'))));$('#materials-picker').open=false;$('#results').scrollIntoView();}}finally{b.disabled=false;}});});
$('#reset').addEventListener('click',resetFilters);
document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>guard(async()=>{if(!await guide.leave())return;
  if(b.dataset.page==='discover'){show('discover');resetFilters();}
  else if(b.dataset.page==='create'){if(householdMode)await guide.landing();else openCreate();}
  else await workshop();})));
guard(async()=>{
  const session=await request('/household/session');
  configureVideoUploads(session.video_uploads_enabled);
  householdMode=session.enabled;
  bindHousehold(session.household);
  if(householdMode)surpriseEligible=new Set();
  if(householdMode&&!session.household){location.replace('/account');return;}
  if(session.household){const link=$('#household-nav');const name = session.provider==='descope'?'Your household':session.household.username;
    link.replaceChildren(node('span',name.slice(0,1).toUpperCase(),'initial'),node('span',name,'house-name'));
    link.setAttribute('aria-label',name+' · Account');
    link.title = name+' · Account';
    link.hidden=false;}
  const deepLink=new URLSearchParams(location.search).get('experience');
  if (deepLink && /^[a-z0-9-]{1,80}$/.test(deepLink)) await detail(deepLink);
  else if (location.search === '?create') {if(householdMode)await guide.landing();else openCreate();}
  else {await catalog();if(householdMode)await personalization.refresh();}
});
