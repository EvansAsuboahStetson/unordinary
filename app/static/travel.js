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
  }

  function invitation(area,result) {
    const code=node('input');
    code.readOnly=true;code.value=result.code;
    code.setAttribute('aria-label','One-use invitation code');
    const box=node('div',undefined,'journey-code');
    box.append(node('strong','Your invitation is ready'),code,
      node('p','Share this code privately with one adult on this installation. They can enter it in My collection before the handoff deadline, for up to seven days. Copy it before leaving this page; it appears here only once.'));
    action('Copy code',box,async()=>{
      code.select();
      await navigator.clipboard.writeText(code.value);
      box.querySelector('strong').textContent='Code copied';
    });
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
      if (panel.isConnected && !panel.closest('[hidden]')) invitation(controls,result);
    },'primary');
    action('My journeys',controls,workshop,'quiet');
    return panel;
  }

  function receive(area) {
    const box=node('details',undefined,'receive-journey');
    const label=node('label','Invitation code'),input=node('input');
    input.autocomplete='off';input.spellcheck=false;input.maxLength=80;
    label.append(input);
    const preview=node('div'),controls=node('div');
    box.append(node('summary','Receive an experience'),node('p','Enter the code another household shared with you. You can preview the activity before deciding whether to join.'),label,controls,preview);
    input.oninput=()=>preview.replaceChildren();
    action('Preview invitation',controls,async()=>{
      const code=input.value.trim();
      preview.replaceChildren();
      const item=await request(api+'/preview','POST',{code});
      if (code!==input.value.trim() || !box.isConnected || box.closest('[hidden]')) return;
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
    const history=node('details',undefined,'route-history');
    const summary=node('summary','View journey');
    summary.setAttribute('aria-label','View journey: '+item.stops[0].title);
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
      if(replace)area.append(node('p','Waiting for another household to accept. Share your code privately with one adult. Lost it? Replacing it cancels the old code.'));
      action(replace?'Replace code':'Pass it onward',area,async()=>{
        if (replace && !confirm('Replace the existing invitation? Its code will stop working.')) return;
        const result=await change('pass');
        if (area.isConnected && !area.closest('[hidden]')) invitation(area,result);
      },'primary');
      if (replace) action('Withdraw invitation',area,()=>reload('withdraw'),'quiet');
    }
    if (item.state==='play') {
      area.append(node('p','Try the activity offline, then log a completed play session. Your reflection stays private.'));
      action('Open activity',area,()=>detail(tip.id),'primary');
    }
    if (item.state==='reinvent') {
      action('Reinvent for this journey',area,async()=>{
        const seq=current(),id=encodeURIComponent(tip.id);
        const [source,context]=await Promise.all([request('/experiences/'+id),request('/local/experiences/'+id+'/origin')]);
        if(seq===current()&&area.isConnected&&!area.closest('[hidden]')) openCreate(source,false,context,null,item.id);
      },'primary');
    }
    if (item.state==='draft') action('Open private drafts',area,guide.landing,'primary');
    if (['play','reinvent','draft'].includes(item.state)) {
      action('Pass it along unchanged',area,async()=>{
        if(!confirm('Pass the approved activity without a new variation? Any linked writing becomes a private independent draft.'))return;
        const result=await change('pass-along');
        if(area.isConnected && !area.closest('[hidden]'))invitation(area,result);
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
