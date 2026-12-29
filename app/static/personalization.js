// Presentation only: eligibility and ranking are authoritative on the server.
const ageNames={'3-4':'3–4','5-8':'5–8','9-12':'9–12','13-17':'13–17',adults:'Adults'};
const $=s=>document.querySelector(s);
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
export function ageText(s){return s.age_bands.map(a=>ageNames[a]||a).join(', ');}
export function suitabilitySummary(x){
  const s=x.suitability;
  return s?'Suggested ages: '+ageText(s)+' · '+s.prep_minutes+' min setup'+(s.seated?' · Seated option':''):'Age, preparation and accessibility guidance not yet available.';
}
export function suitabilityDetails(x){
  const section=el('section',undefined,'suitability-details');
  section.append(el('h3','Is this right for us?'),el('p',suitabilitySummary(x)));
  if(x.suitability?.adaptation)section.append(el('p',x.suitability.adaptation));
  section.append(el('p','Suggested guidance only. An adult should check suitability, environment and supervision before playing.','preference-muted'));
  return section;
}
export function preferenceController({request,art,onOpen,onChange}){
  const host=$('#personalized-discovery'),form=$('#preferences-form'),edit=$('#edit-preferences'),pick=$('#today-pick');
  let state=null,epoch=0,busy=false;
  function loadForm(p){
    form.reset();
    if(!p)return;
    for(const key of ['players','max_minutes','setting','max_prep_minutes'])form.elements[key].value=p[key];
    form.elements.seated_only.checked=p.seated_only;
    for(const key of ['age_bands','materials','interests'])for(const c of form.querySelectorAll('[name='+key+']'))c.checked=p[key].includes(c.value);
  }
  function render(next){
    state=next;
    loadForm(next.preferences);
    edit.textContent=next.preferences?'Edit preferences':'Personalize';
    $('#clear-preferences').hidden=!next.preferences;
    $('#surprise-preference-note').hidden=!next.preferences;
    const r=next.recommendation;
    if(!r){
      pick.replaceChildren(el('p','No experience matches all your saved preferences right now. Try adjusting time, group size or available materials if appropriate. Suitability requirements have not been relaxed.','today-empty'));
    }else{
      const x=r.experience,content=el('div',undefined,'today-content');
      // Use a paragraph rather than duplicating catalog heading names.
      content.append(el('p',next.mode==='personalized'?'PICKED FOR YOUR HOUSEHOLD':'EDITORIAL PICK · PERSONALIZE TO TAILOR','eyebrow'),el('p',x.title,'today-name'),el('p',x.description),el('p',r.total_minutes+' min including preparation · '+x.min_players+'–'+x.max_players+' people','preference-muted'),el('p',suitabilitySummary(x),'preference-muted'));
      const reasons=el('ul',undefined,'today-reasons');
      for(const reason of r.reasons)reasons.append(el('li',reason));
      content.append(reasons);
      const btn=el('button','Let’s do this →','primary');btn.type='button';btn.addEventListener('click',()=>onOpen(x.id));content.append(btn);
      const card=el('div',undefined,'today-card');card.append(art(x),content);
      pick.replaceChildren(card);
    }
    onChange(next.preferences?new Set(next.eligible_ids):null);
  }
  function setOpen(open){form.hidden=!open;edit.setAttribute('aria-expanded',String(open));if(open)form.querySelector('input').focus();}
  edit.addEventListener('click',()=>setOpen(form.hidden));
  async function refresh(){
    host.hidden=false;
    const seq=++epoch;
    try{
      const next=await request('/household/discovery');
      if(seq===epoch)render(next);
    }catch(error){
      if(seq!==epoch)return;
      pick.replaceChildren(el('p','Today’s experience could not load. Refresh Discover to retry.','today-empty'));
      // Fail closed for Surprise until saved preferences can be read.
      onChange(new Set());
    }
  }
  async function update(method,data){
    if(busy)return;
    busy=true;const seq=++epoch;
    for(const c of form.querySelectorAll('input,select,button'))c.disabled=true;
    const status=$('#preferences-status');status.textContent='Saving…';
    try{
      const next=await request('/household/preferences',method,data);
      if(seq===epoch){render(next);status.textContent=method==='DELETE'?'Preferences cleared.':'Preferences saved.';setOpen(false);edit.focus();}
    }catch(error){status.textContent=error.message;}
    finally{busy=false;for(const c of form.querySelectorAll('input,select,button'))c.disabled=false;}
  }
  form.addEventListener('submit',e=>{
    e.preventDefault();const f=new FormData(form);
    update('PUT',{age_bands:f.getAll('age_bands'),players:Number(f.get('players')),max_minutes:Number(f.get('max_minutes')),setting:f.get('setting'),materials:f.getAll('materials'),max_prep_minutes:Number(f.get('max_prep_minutes')),interests:f.getAll('interests'),seated_only:f.has('seated_only')});
  });
  $('#clear-preferences').addEventListener('click',()=>update('DELETE'));
  return {refresh};
}
