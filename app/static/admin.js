import { comparison } from './dna.js';
import {identityConfig} from './identity-config.js';
let provider;
const $=s=>document.querySelector(s);
const states={pending:'Awaiting review',approved:'Approved',needs_changes:'Needs changes',rejected:'Rejected',unpublished:'Unpublished'};
let page=0, epoch=0;
const SIZE=30;
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
async function api(path,method='GET',body){
  const r=await fetch('/api/admin'+path,{method,credentials:'same-origin',headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  const data=await r.json().catch(()=>({}));
  if(!r.ok){const e=new Error(typeof data.detail==='string'?data.detail:'Request failed. Check your inputs.');e.status=r.status;throw e;}
  return data;
}
function notice(text,error=false){$('#notice').textContent=text;$('#notice').classList.toggle('review-error',error);}
function showLogin(message=''){
  $('#login').hidden=provider!=='local';
  $('#local-admin-help').hidden=provider!=='local';
  $('#managed-admin-login').hidden=provider!=='descope';
  ++epoch;$('#queue').hidden=true;$('#items').replaceChildren();$('#household-admin').hidden=true;$('#household-list').replaceChildren();$('#provision-household').reset();$('#household-status').textContent='';$('#logout').hidden=true;$('#login-area').hidden=false;notice(message,!!message);
}
function check(text){const label=el('label',undefined,'checkline'),input=el('input');input.type='checkbox';label.append(input,el('span',text));return [label,input];}
function button(text,fn,cls=''){const b=el('button',text,cls);b.type='button';b.addEventListener('click',fn);return b;}
function trialSummary(item) {
  const panel=el('section',undefined,'trial-summary');
  panel.append(el('h4','Practice round'));
  if (item.trial) {
    panel.append(el('p','Adult reported this version worked · '+item.trial.reported_at+' UTC'),
      el('p','Self-reported. Assess safety and suitability independently.','review-muted'));
    if (item.trial.focus) panel.append(el('p','Creator’s focus · '+item.trial.focus));
  } else panel.append(el('p','No guided play test on record.','review-muted'));
  const original=item.origin?.source;
  if (original) {
    const keys={description:'description',steps:'steps',materials:'materials',minutes:'time',
      min_players:'minimum players',max_players:'maximum players',setting:'setting',safety:'safety notes'};
    const value=(x,k)=>JSON.stringify(k==='materials'?[...x[k]].sort():x[k]);
    const changed=Object.keys(keys).filter(k=>value(original,k)!==value(item,k)).map(k=>keys[k]);
    panel.append(el('p',changed.length?'Differences from current source · '+changed.join(', '):
      'No difference in play details detected. Check the claimed change.',changed.length?'':'review-warning'));
  }
  return panel;
}
function render(item){
  const card=el('article',undefined,'review-card');
  const title=el('div',undefined,'review-top');title.append(el('h3',item.title),el('span',states[item.review_status]||item.review_status,'review-status'));card.append(title);
  card.append(el('p',item.description),el('p',item.category+' · '+item.minutes+' min · '+item.min_players+'–'+item.max_players+' players · '+item.setting,'review-muted'),el('p','Materials: '+(item.materials.join(', ')||'None')),el('h4','Instructions'));
  const steps=el('ol');item.steps.forEach(s=>steps.append(el('li',s)));card.append(steps,el('h4','Safety and supervision'),el('p',item.safety));

  if(item.suitability){
    const s=item.suitability;card.append(el('h4','Suggested suitability — check during safety review'),el('p','Age groups: '+s.age_bands.join(', ')+' · Setup: '+s.prep_minutes+' min · '+(s.seated?'Seated option':'No seated option declared')),el('p',s.adaptation||'No adaptation notes.'));
  }else card.append(el('p','Suitability guidance not provided. This activity will not appear in personalized recommendations.','review-muted'));
  card.append(trialSummary(item));
  if(item.review_reason)card.append(el('p','Latest review note: '+item.review_reason));
  if(item.review_status==='approved'&&!item.published)card.append(el('p','Hidden because an ancestor is unpublished.','review-warning'));
  if(item.flags.length){const warning=el('div',undefined,'review-warning');warning.append(el('h4','Screening suggestions'));const ul=el('ul');item.flags.forEach(s=>ul.append(el('li',s)));warning.append(ul);card.append(warning);}
  if(item.parent_id){
    const source=item.origin;
    const sourceUrl=source?.clip?'/api/admin/submissions/'+encodeURIComponent(item.id)+'/source-video?version_id='+encodeURIComponent(source.clip.version_id):null;
    const remixUrl=item.video?'/api/admin/submissions/'+encodeURIComponent(item.id)+'/video?version='+item.review_version:null;
    card.append(comparison(item,source,item.video,{sourceUrl,remixUrl,admin:true}));
  }else if(item.video){
    const player=el('video');player.controls=true;player.playsInline=true;player.preload='metadata';player.setAttribute('aria-label','Review video for '+item.title);
    player.src='/api/admin/submissions/'+encodeURIComponent(item.id)+'/video?version='+item.review_version;
    const result=el('p',Math.round(item.video.duration)+' seconds · silent clip','review-muted');
    player.addEventListener('error',()=>{result.textContent='Video unavailable or changed. Refresh before approving.';});
    card.append(el('h4','Video demonstration'),player,result);
  }else card.append(el('p','No video attached.','review-muted'));
  const allowed={pending:['approve','request_changes','reject'],unpublished:['approve','request_changes','reject'],approved:['unpublish'],needs_changes:['reject'],rejected:[]}[item.review_status]||[];
  if(allowed.length){
    const form=el('div',undefined,'decision-form');
    const [safetyLabel,safety]=check('I reviewed the instructions, materials, physical safety and supervision.');
    const [privacyLabel,privacy]=check('I reviewed the text and clip for identifying details and consent concerns.');
    const [videoLabel,video]=check(item.video?'I watched the entire video and checked it for safety and privacy.':'I confirm that no video is attached.');
    const [relationshipLabel,relationship]=check('I compared the source and the claimed changes, and confirm this is a relevant reinvention.');
    const [trialLabel,trial]=check('I reviewed the adult’s report and checked that the activity can be followed as written.');
    const [flagsLabel,flags]=check('I inspected each screening flag and resolved any concerns.');
    if(allowed.includes('approve')){
      if(item.trial)form.append(trialLabel);
      if(item.flags.length)form.append(flagsLabel);
      form.append(safetyLabel,privacyLabel,videoLabel);
      if(item.parent_id)form.append(relationshipLabel);
    }
    const reasonLabel=el('label','Review note / reason (required except for approval)'),reason=el('textarea');reason.rows=3;reason.maxLength=600;reasonLabel.append(reason);form.append(reasonLabel);
    const result=el('p',undefined,'review-result');result.setAttribute('role','status');
    const actions=el('div',undefined,'review-actions');
    const labels={approve:'Approve & publish',request_changes:'Request changes',reject:'Reject',unpublish:'Unpublish'};
    let busy=false;
    function sync(){for(const b of actions.querySelectorAll('button'))b.disabled=busy||(b.dataset.action==='approve'?!(safety.checked&&privacy.checked&&video.checked&&(!item.trial||trial.checked)&&(!item.flags.length||flags.checked)&&(!item.parent_id||(relationship.checked&&item.origin?.source_token))):!reason.value.trim());}
    for(const action of allowed){
      const b=button(labels[action],async()=>{
        if(busy)return;
        if(action==='unpublish'&&!confirm('Unpublish this experience? Its descendant remixes will also be hidden.'))return;
        busy=true;sync();result.textContent='Saving decision…';
        try{await api('/submissions/'+encodeURIComponent(item.id)+'/decision','POST',{action,version:item.review_version,reason:reason.value.trim(),trial_checked:trial.checked,flags_checked:flags.checked,safety_checked:safety.checked,privacy_checked:privacy.checked,video_checked:video.checked,relationship_checked:relationship.checked,source_token:item.origin?.source_token||null});await load();notice('Review decision saved.');}
        catch(e){if(e.status===401){showLogin(e.message);return;}result.textContent=e.message;result.classList.add('review-error');}
        finally{busy=false;sync();}
      },action==='approve'?'primary':'');b.dataset.action=action;actions.append(b);
    }
    form.addEventListener('input',sync);form.append(actions,result);card.append(form);sync();
  }
  const history=el('details',undefined,'review-history');history.append(el('summary','Review history'));
  if(item.history.length){const list=el('ul');for(const entry of item.history)list.append(el('li',entry.created_at+' · '+entry.actor+' · '+entry.action+(entry.reason?' — '+entry.reason:'')));history.append(list);}else history.append(el('p','No previous decisions.'));
  card.append(history);return card;
}
async function loadHouseholds(seq){
  if(provider!=='local') {$('#household-admin').hidden=true;return;}
  const data=await api('/households');
  if(seq!==epoch)return;
  $('#household-admin').hidden=!data.enabled;
  if(!data.enabled)return;
  $('#household-list').replaceChildren(...data.households.map(x=>{
    const row=el('li',x.username+' '),result=el('div');
    result.setAttribute('role','status');
    const issue=button('Issue reset code',async()=>{
      if(!window.confirm('Have you verified the adult manager of '+x.username+'? A new code replaces any previous code.'))return;
      issue.disabled=true;
      result.replaceChildren();
      try{
        const data=await api('/households/reset-code','POST',{username:x.username});
        if(!row.isConnected)return;
        const secret=el('input');
        secret.readOnly=true;
        secret.value=data.code;
        secret.setAttribute('aria-label','Private reset code for '+x.username);
        secret.addEventListener('focus',()=>secret.select());
        result.append(el('p','Give this code privately to the adult. It expires in 15 minutes. Choose Forgot password on the account page.'),secret,
          button('Hide code',()=>result.replaceChildren()));
        setTimeout(()=>secret.remove(),data.expires_in*1000);
      }catch(error){result.textContent=error.message;}
      finally{issue.disabled=false;}
    });
    row.append(issue,result);
    return row;
  }));
  if(!data.households.length)$('#household-list').append(el('li','No accounts yet.'));
  const legacy=data.legacy,form=$('#provision-household');
  $('#legacy-claim-label').hidden=legacy.claimed;form.elements.claim_legacy.disabled=legacy.claimed;
  if(legacy.claimed)form.elements.claim_legacy.checked=false;
  $('#legacy-info').textContent=legacy.claimed?'Existing workspace assigned.':legacy.unassigned_drafts+' unassigned submissions · '+legacy.saved+' saved items · '+legacy.completed+' tried markers · '+legacy.editorial_clips+' private editorial clips. Assign only to their owner.';
}
$('#provision-household').addEventListener('submit',async e=>{
  e.preventDefault();const form=e.currentTarget,btn=form.querySelector('button'),seq=epoch;
  if(btn.disabled)return;
  const data={username:form.elements.username.value,password:form.elements.password.value,adult_confirmed:form.elements.adult_confirmed.checked,claim_legacy:form.elements.claim_legacy.checked&&!form.elements.claim_legacy.disabled};
  btn.disabled=true;$('#household-status').textContent='Creating household…';
  try{
    const result=await api('/households','POST',data);
    if(seq!==epoch)return;
    form.reset();await loadHouseholds(seq);
    $('#household-status').textContent='Created '+result.username+'. Use the chosen password on the household sign-in page.';
  }catch(error){if(seq===epoch)$('#household-status').textContent=error.message;}
  finally{btn.disabled=false;}
});
async function load(){
  const seq=++epoch;notice('Loading submissions…');$('#refresh').disabled=true;
  try{
    const items=await api('/submissions?limit='+SIZE+'&offset='+page*SIZE);
    if(seq!==epoch)return;
    $('#login-area').hidden=true;$('#queue').hidden=false;$('#logout').hidden=false;
    $('#items').replaceChildren(...items.map(render));if(!items.length)$('#items').append(el('p','No submissions on this page.','empty'));
    $('#page-number').textContent='Page '+(page+1);$('#prev').disabled=page===0;$('#next').disabled=items.length<SIZE;notice('');await loadHouseholds(seq);
  }catch(e){if(seq!==epoch)return;if(e.status===401||e.status===503)showLogin(e.status===401?'':e.message);else notice(e.message,true);}
  finally{$('#refresh').disabled=false;}
}
$('#login').addEventListener('submit',async e=>{
  e.preventDefault();const form=e.currentTarget,password=form.elements.password.value,b=form.querySelector('button');
  b.disabled=true;notice('Signing in…');
  try{await api('/login','POST',{password});form.reset();page=0;await load();}
  catch(error){notice(error.message,true);}
  finally{b.disabled=false;}
});
$('#logout').addEventListener('click',async()=>{try{await api('/logout','POST',{});showLogin();}catch(e){if(e.status===401)showLogin();else notice(e.message,true);}});
$('#refresh').addEventListener('click',load);
$('#prev').addEventListener('click',()=>{if(page>0){page--;load();}});
$('#next').addEventListener('click',()=>{page++;load();});
identityConfig().then(config=>{provider=config.provider;return load();}).catch(error=>notice(error.message,true));

const removal = document.querySelector('#remove-interest');
removal.addEventListener('submit', async event => {
  event.preventDefault();
  const email = removal.elements.email.value.trim();
  if (!window.confirm('Remove ' + email + ' from the pilot interest list?')) return;
  const status = removal.querySelector('[role=status]');
  try {
    await api('/pilot-interest/remove', 'POST', {email});
    removal.reset();
    status.textContent = 'The address has been removed from the list.';
  } catch (error) {
    status.textContent = error.message;
  }
});
