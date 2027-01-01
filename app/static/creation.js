import { uploadsEnabled } from './video.js';

const prompts = {
  rules:'What will players do differently? Rewrite a play step.',
  materials:'Swap one object for another. Update Materials and explain how to use it.',
  objective:'What will players try to achieve instead? Reflect the new goal in the description or play steps.',
  setting:'Move the activity somewhere new. Change the setting and check safety there.',
  difficulty:'Change the time, group size or steps. How could a beginner join in?',
  story:'Give everyone a role or a mission in your description or play steps.'
};
const stages = ['Name the moment you want to create. What will everyone do?',
  'Picture the group and the space. Choose only what you need.',
  'Write one action per line, then describe how an adult can keep play safe.',
  'Try one round away from the screen. Come back when you know what works.',
  'Read through your idea before submitting it for review.'];
const endpoint = '/household/drafts';
const labels = {title:'Name',description:'Idea',category:'Category',setting:'Setting',mood:'Mood',
  minutes:'Minutes',min_players:'Minimum players',max_players:'Maximum players',
  materials:'Materials',steps:'How to play',safety:'Safety',suitability:'Suitability'};
const $ = selector => document.querySelector(selector);

function display(key,value) {
  if (key==='steps') return value.map((v,i)=>(i+1)+'. '+v).join('\n');
  if (key==='materials') return [...value].sort().join(', ') || 'No materials';
  if (key==='suitability') return value ? ['Ages '+value.age_bands.join(', '),
    value.prep_minutes+' min setup', value.seated?'Seated option':'', value.adaptation].filter(Boolean).join(' · ') : 'Unspecified';
  return String(value);
}

export function creationGuide({request,editor,node,button,art,show,openCreate,formData,updatePreview}) {
  const home = $('#idea-home'), grid = $('#create .work-grid'), status = $('#save-state');
  const panels = [...editor.querySelectorAll(':scope > .sheet:not(#remix-source):not(.create-video)')];
  const submit = editor.querySelector('[type=submit]');
  let active = null, screen = 0;
  const f = editor.elements;

  function fields() {
    const data = new FormData(editor);
    const values = Object.fromEntries(data);
    for (const key of ['materials','suitability_age']) values[key] = data.getAll(key);
    values.suitability_seated = f.suitability_seated.checked;
    delete values.focus;
    return values;
  }

  function snapshot(d) {
    return {journey_id:d.journey,fields:fields(),step:d.step,focus:f.focus?.value || null,
      parent_id:d.source?.id || null,source_token:d.token};
  }

  function report(message,error=false) {
    status.textContent=message;
    status.classList.toggle('error',error);
    $('#idea-retry').hidden=!error;
  }

  // A draft has one writer queue. Changes made during a request are sent next.
  function flush(d=active) {
    if (!d) return Promise.resolve();
    clearTimeout(d.timer);
    if (d.writing) return d.writing;
    if (!d.pending) return Promise.resolve();
    d.writing = (async()=>{
      while (d.pending) {
        const pending=d.pending;
        const result=await request(endpoint+'/'+d.id,'PUT',{...pending,version:d.version});
        d.version=result.version;
        if (d.pending===pending) d.pending=null;
      }
      if (active===d) report('Saved privately');
    })().catch(error=>{
      if (active===d) report('Unsaved. '+error.message,true);
      throw error;
    }).finally(()=>{d.writing=null;});
    return d.writing;
  }

  function schedule() {
    const d=active;
    if (!d) return;
    d.pending=snapshot(d);
    report('Saving…');
    clearTimeout(d.timer);
    d.timer=setTimeout(()=>flush(d).catch(()=>{}),450);
  }

  async function leave() {
    const d=active;
    if (!d) return true;
    if ($('#create-video-file').files.length && !window.confirm('Only your writing is saved. Leave and select the video again later?')) return false;
    try {await flush(d);}
    catch {
      if (!window.confirm('Your latest edits could not be saved. Leave and lose these edits?')) return false;
    }
    if (active!==d) return false;
    active=null;
    return true;
  }
  window.addEventListener('beforeunload',e=>{
    if (active?.pending) {e.preventDefault();e.returnValue=true;}
  });
  document.addEventListener('visibilitychange',()=>{
    if (document.hidden) flush().catch(()=>{});
  });
  $('#idea-retry').onclick=()=>flush().catch(()=>{});

  async function landing() {
    if (!await leave()) return;
    const generation=++screen;
    show('create');
    history.replaceState(null,'',location.pathname+'?create');
    home.hidden=false;grid.hidden=true;
    $('#create-title').textContent='Every experience starts with an idea.';
    $('#create-description').textContent='Start fresh, give a favorite a twist or pick up where you left off.';
    $('#source-picker').hidden=true;
    const list=$('#idea-list');
    list.textContent='Loading your drafts…';
    let drafts;
    try { drafts=await request(endpoint); }
    catch (error) {
      if (generation===screen) list.textContent='Could not load your drafts. '+error.message;
      return;
    }
    if (generation!==screen) return;
    list.replaceChildren();
    if (!drafts.length) list.append(node('p','Your ideas will appear here as you write. Only your household can see them.'));
    for (const draft of drafts) {
      const row=node('article'), info=node('div');
      info.append(node('h3',draft.fields.title.trim()||'Untitled idea'),
        node('p',(draft.journey_id?'Traveling · ':'')+(draft.parent_id?'Reinvention':'Original')+' · Step '+(draft.step+1)+' of 5'+(draft.trial==='worked'?' · Tried':draft.trial==='needs_changes'?' · Needs changes':'')));
      if(draft.parent_id&&draft.fields.change_note)info.append(node('p',draft.fields.change_note,'draft-change'));
      row.append(info,button('Resume',()=>start(draft.parent_id,draft)),
        button('Discard',async()=>{
          if (!window.confirm('Permanently discard this private draft?')) return;
          await request(endpoint+'/'+draft.id+'?version='+draft.version,'DELETE');
          if (generation===screen && !$('#create').hidden) await landing();
        },'quiet'));
      list.append(row);
    }
  }

  async function start(id,draft=null) {
    const generation=++screen;
    let source=null, context=null;
    if (id) {
      try {
        [source,context]=await Promise.all([request('/experiences/'+id),
          request('/local/experiences/'+id+'/origin')]);
      } catch (error) {
        if (!draft || !error.message.includes('not found')) throw error;
      }
    }
    if (generation!==screen || $('#create').hidden) return;
    if (draft && id && context?.source_token!==draft.source_token) {
      const recovery=node('section',undefined,'sheet');
      recovery.append(node('h2','The original has changed or is unavailable'),
        node('p','Your private writing is still here. Copy what you need before starting a fresh reinvention.'));
      const text=node('textarea');
      text.readOnly=true;
      text.rows=10;
      text.setAttribute('aria-label','Saved draft text');
      const x=draft.fields;
      text.value=[x.title,x.description,x.materials.join(', '),x.steps,x.safety,x.change_note,x.suitability_adaptation].join('\n\n');
      recovery.append(text,button('Back to my ideas',landing));
      $('#idea-list').replaceChildren(recovery);
      text.focus();
      return;
    }
    openCreate(source,false,context,draft);
  }

  $('#idea-new').onclick=()=>openCreate();
  $('#idea-exit').onclick=()=>landing().catch(error=>report(error.message,true));
  $('#idea-remix').onclick=async()=>{
    const search=$('#source-search'), list=$('#source-list');
    $('#source-picker').hidden=false;
    search.value='';search.focus();
    list.textContent='Finding activities…';
    try {
      const [catalog,work]=await Promise.all([request('/experiences'),request('/workshop')]);
      const tried=new Set(work.completed.map(x=>x.id));
      catalog.sort((a,b)=>Number(tried.has(b.id))-Number(tried.has(a.id)));
      search.oninput=()=>{
        list.replaceChildren();
        for (const x of catalog.filter(x=>x.title.toLowerCase().includes(search.value.trim().toLowerCase()))) {
          const choice=button(x.title,()=>start(x.id));
          choice.prepend(art(x));
          if (tried.has(x.id)) choice.append(node('small','Tried'));
          list.append(choice);
        }
        if (!list.children.length) list.append(node('p','No matches. Try another name.'));
      };
      search.oninput();
    } catch (error) {list.textContent=error.message;}
  };

  function review() {
    const area=$('#idea-review'), original=active.source, data=formData(editor);
    area.replaceChildren(node('h2',original?'What evolved?':'Your experience'));
    if (original) {
      const focus=f.focus.value;
      area.append(node('p',focus[0].toUpperCase()+focus.slice(1)+' · '+data.change_note));
      if (data.description.trim()===original.description.trim()) {
        area.append(node('p','You kept the original description. Check that it still fits your new way to play.','review-tip'));
      }
    }
    for (const [key,label] of Object.entries(labels)) {
      const proposed=display(key,data[key]), before=original && display(key,original[key]);
      if (original && before===proposed) continue;
      const block=node('div'), pair=node('div',undefined,original?'variation':'');
      block.append(node('h3',label),pair);
      for (const [heading,value] of original ? [['Original',before],['Your version',proposed]] : [['',proposed]]) {
        const part=node('div',value,'value');
        if (heading) part.prepend(node('small',heading));
        pair.append(part);
      }
      area.append(block);
    }
  }

  function practice() {
    const data=formData(editor), plan=$('#trial-plan');
    $('#trial-title').textContent=data.title;
    const kit=data.materials.join(', ') || 'No materials';
    const group=data.min_players===data.max_players?data.min_players:data.min_players+'–'+data.max_players;
    plan.replaceChildren(node('p',data.minutes+' min · '+group+' '+(group===1?'player':'players')+' · '+(data.setting==='either'?'Anywhere':data.setting)),
      node('p',data.materials.length?'Bring '+kit:kit),node('p',data.description));
    if (data.suitability) {
      plan.append(node('p',display('suitability',data.suitability)));
    }
    const list=node('ol');
    for(const step of data.steps) list.append(node('li',step));
    plan.append(list);
    $('#trial-safety').textContent=data.safety;
    $('#trial-result').textContent=active.trial==='worked'?'You tried this version.':
      active.trial==='needs_changes'?'Saved privately. Go back to edit, then try another round.':'';
    $('#trial-worked').textContent=active.trial==='worked'?'Continue to review →':'I tried this version and it worked';
  }

  async function recordTrial(outcome) {
    const d=active;
    if (!d || d.step!==3 || d.reporting) return;
    if (d.trial==='worked' && outcome==='worked') {move(4);return;}
    d.reporting=true;
    const controls=[...document.querySelectorAll('#idea-trial button,#guide button,#guide-actions button,nav button')];
    controls.forEach(b=>b.disabled=true);
    try {
      await flush(d);
      const result=await request(endpoint+'/'+d.id+'/trial','POST',{version:d.version,outcome});
      d.version=result.version;
      d.trial=result.trial;
      d.step=outcome==='worked'?4:3;
      if (active===d) draw(outcome==='worked');
    } catch(error) {
      $('#trial-result').textContent=error.message;
    } finally {
      d.reporting=false;
      controls.forEach(b=>b.disabled=false);
    }
  }
  $('#trial-worked').onclick=()=>recordTrial('worked');
  $('#trial-change').onclick=()=>recordTrial('needs_changes');
  $('#trial-later').onclick=()=>$('#idea-exit').click();

  function draw(focus=false) {
    const {step,source}=active;
    panels.forEach((panel,i)=>panel.hidden=i!==step);
    $('#remix-source').hidden=!source || step!==0;
    $('.create-video').hidden=!uploadsEnabled||step!==4;
    $('#idea-back').hidden=step===0;
    $('#idea-next').hidden=step>=3;
    $('#idea-next').textContent=step===2?'Try it out →':'Continue →';
    submit.hidden=step!==4;
    [...$('#guide-progress').children].forEach((li,i)=>{
      li.classList.toggle('past',i<step);
      if (i===step) li.setAttribute('aria-current','step');
      else li.removeAttribute('aria-current');
    });
    const example=source?.id==='cup-kingdom' && f.focus?.value==='objective'
      ? ' Try rolling between towers instead of knocking them down.' : '';
    $('#guide-hint').textContent=stages[step]+(step>=3?'':' '+(prompts[f.focus?.value]||'')+example);
    $('#submit-status').textContent='';
    if (step===3) practice();
    if (step===4) review();
    if (focus) {
      const target=$('#guide-progress');
      target.tabIndex=-1;target.focus({preventScroll:true});target.scrollIntoView({block:'start'});
    }
  }

  function next() {
    if (!active || active.step>=3) return;
    const step=active.step;
    for (const input of editor.querySelectorAll('input,textarea,select')) {
      if (input.closest('section')?.hidden) continue;
      if (!input.validity.valid) {
        const detail=input.closest('details');
        if (detail) detail.open=true;
        input.reportValidity();return;
      }
    }
    const hint=$('#guide-hint');
    const warn=text=>{hint.textContent=text;hint.tabIndex=-1;hint.focus();};
    if (step===0 && (f.title.value.trim().length<3 || f.description.value.trim().length<12))
      return warn('Write a name of at least 3 characters and an idea of at least 12.');
    if (step===1) {
      const s=formData(editor).suitability;
      if (s && (!s.age_bands.length || s.prep_minutes===null || (s.seated && s.adaptation.length<8))) {
        $('.creator-suitability').open=true;
        return warn('Include ages and preparation time. For seated play, add an adaptation of at least 8 characters.');
      }
    }
    if (step===2 && (f.safety.value.trim().length<8 || (active.source && f.change_note.value.trim().length<8)))
      return warn('Add at least 8 characters for safety and for any change explanation.');
    if (step===2 && active.source) {
      const x=active.source,y=formData(editor), focus=f.focus.value;
      const normalize=text=>text.toLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
      const steps=normalize(x.steps.join(' '))!==normalize(y.steps.join(' '));
      const story=steps || normalize(x.description)!==normalize(y.description);
      const changed={rules:steps,objective:story,story,setting:x.setting!==y.setting,
        materials:display('materials',x.materials)!==display('materials',y.materials),
        difficulty:steps || ['minutes','min_players','max_players'].some(k=>x[k]!==y[k])};
      if (!changed[focus]) return warn('A new name alone won’t change the game. '+prompts[focus]);
    }
    move(step+1);
  }

  function move(step) {
    active.step=step;draw(true);schedule();flush().catch(()=>{});
  }
  $('#idea-next').onclick=next;
  $('#idea-back').onclick=()=>{if(active?.step)move(active.step-1);};
  editor.addEventListener('input',e=>{
    if (!active || !e.target.name) return;
    active.trial=null;
    if (e.target.name==='focus') draw();
    schedule();
  });

  function begin(enabled,source,context,draft,journey) {
    ++screen;
    home.hidden=true;grid.hidden=false;
    $('#create').classList.toggle('guided',enabled);
    $('#guide').hidden=$('#guide-actions').hidden=!enabled;
    editor.noValidate=enabled;
    $('#idea-review').hidden=true;
    $('#idea-trial').hidden=true;
    $('.create-video').hidden=!uploadsEnabled;
    for (const panel of panels.slice(0,3)) panel.hidden=false;
    active=null;
    f.steps.removeAttribute('maxlength');
    if (!enabled) return;
    history.replaceState(null,'',location.pathname+'?create');
    active={source,journey:draft?.journey_id||journey||null,token:context?.source_token||null,trial:draft?.trial||null,
      step:draft?.step===4 && draft.trial!=='worked'?3:draft?.step||0,
      id:draft?.id||crypto.randomUUID(),version:draft?.version||0};
    $('#create-title').textContent=source?'Reinvent '+source.title:'Create something new';
    $('#create-description').textContent=source?'Keep what you loved. Change how it plays.':'Shape a small idea into something you can try together.';
    if (active.journey) $('#create-description').textContent='Traveling experience · Your version joins the journey only after approval.';
    if (source) {
      const group=node('fieldset'),choices=node('div',undefined,'focus-options');
      group.append(node('legend','What would you change?'),choices);
      for (const key of Object.keys(prompts)) {
        const label=node('label',key[0].toUpperCase()+key.slice(1)),input=node('input');
        input.type='radio';input.name='focus';input.value=key;input.required=true;
        input.checked=draft?.focus===key;
        label.prepend(input);choices.append(label);
      }
      $('#remix-source').append(node('p',source.description),group);
    }
    if (draft) {
      for (const [key,value] of Object.entries(draft.fields)) {
        if (Array.isArray(value)) {
          for (const input of editor.querySelectorAll('[name="'+key+'"]')) input.checked=value.includes(input.value);
        } else if (typeof value==='boolean') f[key].checked=value;
        else f[key].value=value;
      }
      updatePreview();
    }
    editor.elements.steps.maxLength=3000;
    report(draft?'Saved privately':'Autosaves as you write');
    draw();
  }

  // A quick version is a normal private draft, never a submission or play test.
  function capture(x,turn,current,journeys){
    const panel=node('section',undefined,'quick-version');
    const form=node('form'),label=node('label',turn?'What did you change?':'What rule did your kid change?'),line=node('textarea');
    line.rows=2;line.maxLength=300;line.required=true;
    line.placeholder='We changed one rule…';
    label.append(line);
    const save=node('button','Save our version','primary');
    save.type='submit';
    const status=node('p');status.setAttribute('role','status');
    line.addEventListener('input',()=>{status.textContent='';});
    const id=crypto.randomUUID();
    const full=button('Open full editor',async()=>{
      const context=await request('/local/experiences/'+encodeURIComponent(x.id)+'/origin');
      if(!current())return;
      openCreate(x,false,context,null,turn?.id);
      if(line.value.trim()){
        f.change_note.value=line.value.trim();
        f.change_note.dispatchEvent(new Event('input',{bubbles:true}));
      }
    },'quiet');
    form.append(label,node('p','One sentence is enough. Only your household sees this draft. Leave out names and personal details.'),save,full,status);
    panel.append(form);
    form.addEventListener('submit',async e=>{
      e.preventDefault();
      const note=line.value.trim();
      if(!note){status.textContent='Write one change before saving.';line.focus();return;}
      if(save.disabled||full.disabled)return;
      save.disabled=full.disabled=line.disabled=true;
      status.textContent='Saving privately…';
      try{
        const context=await request('/local/experiences/'+encodeURIComponent(x.id)+'/origin');
        if(!current())return;
        const fields={title:x.title,description:x.description,category:x.category,setting:x.setting,
          mood:x.mood,cover:x.cover||'auto',materials:x.materials,steps:x.steps.join('\n'),
          minutes:String(x.minutes),min_players:String(x.min_players),max_players:String(x.max_players),
          safety:x.safety,change_note:note};
        const draft={version:0,fields,step:0,focus:null,parent_id:x.id,
          source_token:context.source_token,journey_id:turn?.id||null};
        const result=await request(endpoint+'/'+id,'PUT',draft);
        if(!current())return;
        if(turn)turn.draft=true;
        const resume=button('Develop our version',()=>openCreate(x,false,context,
          {...draft,id,version:result.version,trial:null}),'primary');
        panel.replaceChildren(node('h3','You made it your own.'),node('p',note,'draft-change'),
          node('p','Saved privately in Create. Update the instructions and try your version before submitting it for review.'),
          resume,button('View private drafts',landing,'quiet'));
        if(turn)panel.append(button('View journey',journeys,'quiet'));
        panel.tabIndex=-1;panel.focus();
      }catch(error){
        status.textContent=error.message;
        save.disabled=full.disabled=line.disabled=false;
      }
    });
    return panel;
  }

  return {begin,landing,leave,capture,
    advance() {
      if (!active) return true;
      if (active.step<3) {next();return false;}
      return active.step===4 && active.trial==='worked' && editor.reportValidity();
    },
    sync(busy,finished) {
      if (!active) return;
      submit.hidden=finished || active.step!==4;
      for (const b of [$('#idea-back'),$('#idea-next'),$('#idea-exit')]) b.disabled=busy;
    },
    get editing(){return !!active;},
    async submit() {
      const d=active;
      await flush(d);
      const result=await request(endpoint+'/'+d.id+'/submit','POST',{version:d.version});
      active=null;
      $('#guide').hidden=$('#guide-actions').hidden=true;
      return result;
    }
  };
}
