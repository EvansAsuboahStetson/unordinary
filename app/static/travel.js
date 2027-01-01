// The shared timeline contains approved activities only. Keep invitation codes out of URLs.
import { nextMilestone, calendarDate } from './living-ui.mjs';
const api='/household/journeys';
const states={
  ready:'Ready to pass on', invited:'Invitation open', waiting:'With another household',
  play:'Your turn to play', reinvent:'Ready to reinvent', draft:'Draft in progress',
  submitted:'Your submission is in review', expired:'Your turn has expired',
  'expired-steward':'Ready to recover', unavailable:'Journey unavailable'
};

export function traveling({request,node,button,art,detail,workshop,openIdeas,openCreate,guide,current}) {
  function action(label,area,fn,style='secondary') {
    const error=node('p','','journey-error');
    error.setAttribute('role','alert');
    const control=button(label,async()=>{
      error.textContent='';
      try {await fn();} catch(e) {error.textContent=e.message;}
    },style);
    area.append(control,error);
    return control;
  }

  function deadline(seconds){
    return new Date(seconds*1000).toLocaleString(undefined,{
      month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'
    });
  }

  function invitation(area,result,title) {
    const code=node('input');
    code.readOnly=true;code.value=result.code;
    code.setAttribute('aria-label','One-use invitation code');
    const box=node('div',undefined,'journey-code');
    const until=deadline(result.expires);
    const message='We’d love your household to try “'+title+'” and make it your own! '
      +'On the same Unordinary installation, open My collection, then Journeys, then Receive an experience. '
      +'Preview before joining. One new household can use this before '+until+'. Invitation code: '+result.code;
    const feedback=node('p');feedback.setAttribute('role','status');
    const manual=node('textarea');
    manual.readOnly=true;manual.rows=6;manual.hidden=true;manual.value=message;
    manual.setAttribute('aria-label','Invitation to copy manually');
    box.append(node('strong','Your invitation is ready'),node('p','Send privately to one adult from a household new to this journey on this installation.'),
      code,node('strong','Use once before '+until),node('p','Copy before leaving. This code is shown only once.'));
    action('Copy invitation',box,async()=>{
      try{
        await navigator.clipboard.writeText(message);
        feedback.textContent='Invitation copied with the code and directions. Send it privately.';
      }catch{
        manual.hidden=false;manual.focus();manual.select();
        feedback.textContent='Copy the selected invitation and send it privately.';
      }
    },'primary');
    box.append(manual,feedback);
    action('View journeys',box,workshop,'quiet');
    area.replaceChildren(box);
    code.focus();code.select();
  }

  function startPanel(x) {
    const panel=node('section',undefined,'travel-start');
    panel.append(node('p','TRAVELING EXPERIENCES','eyebrow'),node('h3','Where could this idea go?'),
      node('p','Invite another household to play and reinvent this experience. Participants see approved versions and change notes. Your journal and private clips stay private.'));
    const controls=node('div');
    panel.append(controls);
    const existing=node('p');
    panel.append(existing);
    request(api).then(items=>{
      if(!panel.isConnected||panel.closest('[hidden]'))return;
      if(items.some(t=>t.stops.some(stop=>stop.id===x.id)) && !controls.querySelector('.journey-code')){
        existing.textContent='This activity is already on a journey.';
        controls.querySelector('button').hidden=true;
      }
    }).catch(()=>{ /* The server also prevents duplicate starts. */ });
    action('Start a journey',controls,async()=>{
      const result=await request(api+'/start/'+encodeURIComponent(x.id),'POST');
      if (panel.isConnected && !panel.closest('[hidden]')) invitation(controls,result,x.title);
    },'primary');
    action('My journeys',controls,workshop,'quiet');
    return panel;
  }

  function receive(area) {
    const box=node('details',undefined,'receive-journey');
    const label=node('label','Invitation code'),input=node('input');
    input.autocomplete='off';input.spellcheck=false;input.maxLength=800;
    const readCode=()=>{
      const text=input.value.trim();
      return text.match(/Invitation code:\s*([A-Za-z0-9_-]{24})$/)?.[1]||text;
    };
    label.append(input);
    const preview=node('div'),controls=node('div');
    box.append(node('summary','Receive an experience'),node('p','Paste the invitation or enter its code. You can preview the activity before deciding whether to join.'),label,controls,preview);
    input.oninput=()=>preview.replaceChildren();
    action('Preview invitation',controls,async()=>{
      const code=readCode();
      preview.replaceChildren();
      if(!/^[A-Za-z0-9_-]{24}$/.test(code)){
        preview.append(node('p','Enter the 24-character code or paste the complete invitation.'));
        return;
      }
      const item=await request(api+'/preview','POST',{code});
      if (code!==readCode() || !box.isConnected || box.closest('[hidden]')) return;
      const steps=node('ol');
      for(const step of item.steps) steps.append(node('li',step));
      preview.append(node('h3',item.title),node('p',item.description),
        node('p',item.minutes+' min · '+item.min_players+'–'+item.max_players+' players · '+item.setting),
        node('p','Materials · '+(item.materials.join(', ')||'None')),steps,node('p',item.safety,'notice'),
        node('p','Join only if you want to. You have 14 days to contribute, pass it along unchanged or release your turn. Other participants see approved activity text and change notes, never your journal or private videos. Leave out identifying details.'));
      action('Accept journey',preview,async()=>{
        const seq=current();
        await request(api+'/accept','POST',{code});
        if (seq===current()) await workshop();
      },'primary');
      action('Not now',preview,()=>{preview.replaceChildren();input.value='';box.open=false;},'quiet');
    });
    area.append(box);
  }

  function timeline(item) {
    const card=node('article',undefined,'route-card');
    const tip=item.stops.at(-1);
    if (!tip) {
      card.append(node('h3','Journey unavailable'),node('p','An activity on this route is no longer visible.'));
      return card;
    }
    card.setAttribute('aria-label','Journey: '+item.stops[0].title);
    const title=node('div',undefined,'route-title'),heading=node('div');
    heading.append(node('h3',item.stops[0].title),node('p',item.households+' contributing '+(item.households===1?'household':'households')+(item.reinventions?' · '+item.reinventions+' '+(item.reinventions===1?'new way to play':'new ways to play'):''),'journey-count'));
    title.append(heading,node('strong',states[item.state]));
    const preview=node('div',undefined,'route-preview');
    function previewStop(stop,label){
      const cell=node('div',undefined,'route-preview-stop');
      const marker=node('span',label==='Where it began'?'✦':String(item.reinventions),'stop-marker');
      marker.setAttribute('aria-hidden','true');
      cell.append(marker);
      cell.append(node('small',label),button(stop.title,()=>detail(stop.id),'quiet'));
      return cell;
    }
    preview.append(previewStop(item.stops[0],'Where it began'));
    const flight=node('span',undefined,'route-flight');
    flight.setAttribute('aria-hidden','true');
    preview.append(flight);
    const milestone=node('div',undefined,'route-milestone');
    card.append(title,preview);
    if(item.reinventions){
      preview.append(previewStop(tip,'Latest variation'));
      const target=nextMilestone(item.reinventions);
      const description=node('p',undefined,'journey-count');
      description.append(node('strong','Next Homecoming'),document.createTextNode(' · '+item.reinventions+' of '+target+' approved reinventions'));
      const progress=node('progress');
      progress.max=target;progress.value=item.reinventions;
      progress.setAttribute('aria-label','Approved reinventions toward the next celebration');
      milestone.append(description,progress);
      card.append(milestone);
    }else{
      milestone.append(node('strong','Waiting for its first creative twist'),
        node('p','First inspiration arrives when the first reinvention is approved.','journey-count'));
      preview.append(milestone);
    }
    const moments=node('div',undefined,'journey-moments');
    function moment(label,text){
      const line=node('div');
      line.append(node('strong',label),node('p',text));
      moments.append(line);
    }
    if(item.reinventions){
      moment(item.reinventions===1?'First inspiration':'A new way to play',tip.change||tip.title);
    }
    if(item.state==='waiting'&&item.accepted){
      moment('Invitation accepted','Another household has taken the next turn.');
    }
    if(item.play_shared)moment('Played together','A household confirmed playing “'+tip.title+'”.');
    if(item.state==='draft')moment('Your version is saved','Only your household can see this draft.');
    if(moments.childElementCount)card.append(moments);
    const history=node('details',undefined,'route-history');
    const summary=node('summary','Game Passport');
    summary.setAttribute('aria-label','Game Passport: '+item.stops[0].title);
    history.append(summary);
    const route=node('ol',undefined,'route-stops');
    route.setAttribute('aria-label','Journey stops in order');
    const status=node('div',undefined,'route-history-status');
    status.setAttribute('aria-live','polite');
    history.append(route,status);
    let offset=0,loading=false,finished=false;
    function renderStops(stops){
      for(const stop of stops){
        const li=node('li');
        li.append(node('small',stop.position?'Reinvention '+stop.position:'Original'),button(stop.title,()=>detail(stop.id),'quiet'));
        if(stop.change)li.append(node('p',stop.change));
        const regions=new Intl.DisplayNames(undefined,{type:'region'});
        const destination=node('p','','stamp-destination');
        function showCountry(code){
          destination.replaceChildren();
          if(!code)return;
          const flag=node('span',Array.from(code,letter=>String.fromCodePoint(127397+letter.charCodeAt(0))).join(''));
          flag.setAttribute('aria-hidden','true');
          destination.append(flag,regions.of(code));
        }
        showCountry(stop.country);
        li.append(destination);
        if(stop.id===item.own_stamp){
          const edit=action('Edit stamp country',li,async()=>{
            if(li.querySelector('select'))return;
            const codes=await request(api+'/passport-countries');
            const select=node('select');
            select.setAttribute('aria-label','Country for this stamp (optional)');
            select.add(new Option('Leave country blank',''));
            for(const code of codes)select.add(new Option(regions.of(code),code));
            select.value=stop.country||'';
            if(li.querySelector('select'))return;
            const editor=node('div',undefined,'stamp-editor');
            const label=node('label','Country for this stamp (optional)');
            label.append(select);editor.append(label);li.append(editor);
            edit.hidden=true;
            const close=()=>{editor.remove();edit.hidden=false;edit.focus();};
            action('Save country',editor,async()=>{
              const saved=await request(api+'/'+item.id+'/passport/'+encodeURIComponent(stop.id),'PUT',{country:select.value});
              stop.country=saved.country;showCountry(stop.country);close();
            });
            editor.append(button('Cancel',close,'quiet'));select.focus();
          });
        }
        route.append(li);
      }
    }
    async function loadHistory(){
      if(loading||finished)return;
      loading=true;status.replaceChildren(node('p','Loading journey…'));
      try{
        const page=await request(api+'/'+encodeURIComponent(item.id)+'/stops?offset='+offset);
        if(!history.isConnected||history.closest('[hidden]'))return;
        renderStops(page.stops);
        offset=page.next_offset;finished=offset===null;
        status.replaceChildren();
        if(!finished)status.append(button('Load more stops',loadHistory,'quiet'));
      }catch(error){
        if(history.isConnected&&!history.closest('[hidden]')){
          status.replaceChildren(node('p',error.message),button('Retry history',loadHistory,'quiet'));
        }
      }finally{loading=false;}
    }
    history.open=Boolean(item.reinventions);
    history.addEventListener('toggle',()=>{if(history.open&&!route.childNodes.length)void loadHistory();});
    const area=node('div',undefined,'travel-actions');
    card.append(area,history);
    const change=verb=>request(api+'/'+item.id+'/'+verb,'POST',{revision:item.revision});
    const reload=async verb=>{
      const seq=current();
      await change(verb);
      if (seq===current()&&area.isConnected&&!area.closest('[hidden]')) await workshop();
    };
    if (['ready','invited'].includes(item.state)) {
      const replace=item.state==='invited';
      if(replace)area.append(node('p','Invitation open until '+deadline(item.invite_expires)+'. Replacing the code cancels the old one.'));
      action(replace?'Replace code':'Pass it onward',area,async()=>{
        if (replace && !confirm('Replace the existing invitation? Its code will stop working.')) return;
        const result=await change('pass');
        if (area.isConnected && !area.closest('[hidden]')) invitation(area,result,tip.title);
      },'primary');
      if (replace) action('Withdraw invitation',area,()=>reload('withdraw'),'quiet');
    }
    if (item.state==='play') {
      area.append(node('p','Try the activity offline, then log a completed play session. Your reflection stays private.'));
      action('Open activity',area,()=>detail(tip.id),'primary');
    }
    if (item.state==='reinvent') {
      area.append(node('p','Describe what you changed in your reinvention. Once approved, it becomes your household’s passport stamp.'));
      action('Reinvent for this journey',area,async()=>{
        const seq=current(),id=encodeURIComponent(tip.id);
        const [source,context]=await Promise.all([request('/experiences/'+id),request('/local/experiences/'+id+'/origin')]);
        if(seq===current()&&area.isConnected&&!area.closest('[hidden]')) openCreate(source,false,context,null,item.id);
      },'primary');
    }
    if(['reinvent','draft'].includes(item.state)&&!item.play_shared){
      const consent=node('div',undefined,'play-consent');
      consent.append(node('p','Let journey participants know this version was played. Your identity and journal stay private.'));
      action('Share play milestone',consent,()=>reload('share-play'),'secondary');
      area.append(consent);
    }
    if (item.state==='draft') action('Open private drafts',area,guide.landing,'primary');
    if (['play','reinvent','draft'].includes(item.state)) {
      action('Pass it along unchanged',area,async()=>{
        if(!confirm('Pass the approved activity without a new variation? Any linked writing becomes a private independent draft.'))return;
        const result=await change('pass-along');
        if(area.isConnected && !area.closest('[hidden]'))invitation(area,result,tip.title);
      });
    }
    if (['play','reinvent','draft','expired'].includes(item.state)) {
      action('Release my turn',area,async()=>{
        if(confirm('Give the previous household another chance to pass this on? Any unfinished writing remains in your private drafts.')) await reload('release');
      },'quiet');
    }
    if(item.deadline && item.state!=='submitted'){
      const label=['play','reinvent','draft'].includes(item.state)?'Your turn until ':['expired','expired-steward'].includes(item.state)?'Deadline passed on ':'Handoff available until ';
      const clock=new Date(item.deadline*1000).toLocaleTimeString(undefined,{hour:'numeric',minute:'2-digit'});
      area.append(node('p',label+calendarDate(item.deadline)+' at '+clock+'.','homecoming-muted'));
    }
    if(item.can_renew)action('Extend my turn by 14 days',area,()=>reload('renew'),'quiet');
    if(item.can_recover)action('Recover journey',area,async()=>{
      if(confirm('Recover this expired handoff? Any unfinished writing stays private with its author.'))await reload('recover');
    },'secondary');
    if (item.state==='submitted') {
      area.append(node('p','Your version joins this journey after approval. Check My ideas for updates.'));
      action('View my submissions',area,openIdeas,'primary');
    }
    return card;
  }

  function collection() {
    const panel=node('section',undefined,'journeys');
    const intro=node('div',undefined,'travel-intro'),copy=node('div');
    copy.append(node('p','HOUSEHOLD JOURNEYS','eyebrow'),node('h2','Traveling experiences'),
      node('p','Each Homecoming celebrates a milestone. Your idea can keep traveling.'));
    const image=art({id:'sound-map'});
    intro.append(copy,image);
    panel.append(intro);
    receive(panel);
    const list=node('div',undefined,'route-list');
    list.setAttribute('aria-live','polite');
    panel.append(list);
    async function load(){
      list.replaceChildren(node('p','Loading journeys…'));
      try{
        const items=await request(api);
        if(!panel.isConnected||panel.closest('[hidden]'))return;
        list.replaceChildren(...items.map(timeline));
        if(!items.length)list.append(node('p','No journeys yet. Choose an approved idea to invite another household.','empty'),button('Find my approved ideas',openIdeas,'secondary'));
      }catch(error){
        if(panel.isConnected&&!panel.closest('[hidden]'))list.replaceChildren(node('p',error.message),button('Retry journeys',load));
      }
    }
    void load();
    return panel;
  }
  return {collection,startPanel};
}
