// The shared timeline contains approved activities only. Keep invitation codes out of URLs.
const api='/household/journeys';
const states={
  ready:'Ready to pass on', invited:'Invitation open', waiting:'With another household',
  play:'Your turn to play', reinvent:'Ready to reinvent', draft:'Draft in progress',
  submitted:'Your submission is in review', expired:'Your turn has expired',
  'expired-steward':'Handoff needs attention', unavailable:'Journey unavailable'
};

export function traveling({request,node,button,art,detail,workshop,openCreate,guide,current}) {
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
      node('p','Share this code privately with one adult on this installation. They can enter it in My collection before the handoff deadline, for up to seven days. It appears here only once.'));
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
    box.append(node('summary','Receive an experience'),label,controls,preview);
    input.oninput=()=>preview.replaceChildren();
    action('Preview invitation',controls,async()=>{
      const code=input.value.trim();
      preview.replaceChildren();
      const item=await request(api+'/preview','POST',{code});
      if (code!==input.value.trim() || !box.isConnected) return;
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
    const title=node('div',undefined,'route-title');
    title.append(node('h3',item.stops[0].title),node('strong',states[item.state]));
    const route=node('ol',undefined,'route-stops');
    function renderStops(stops) {
      for(const stop of stops) {
        const li=node('li');
        li.append(node('small',stop.position?'Stop '+stop.position:'Original'),button(stop.title,()=>detail(stop.id),'quiet'));
        if(stop.change) li.append(node('p',stop.change));
        route.append(li);
      }
    }
    renderStops(item.stops);
    if(item.stops.length>2) {
      route.tabIndex=0;
      route.setAttribute('aria-label','Journey stops in order');
      requestAnimationFrame(()=>{route.scrollLeft=route.scrollWidth;});
    }
    card.append(title,node('p',item.reinventions+' approved '+(item.reinventions===1?'reinvention':'reinventions')+' · '+item.households+' contributing '+(item.households===1?'household':'households')),route);
    if(item.has_earlier_stops){
      const pager=node('div');card.append(node('p','Showing the original and recent stops.'),pager);
      let offset=0;
      action('View full journey',pager,async()=>{
        const page=await request(api+'/'+encodeURIComponent(item.id)+'/stops?offset='+offset);
        if(!pager.isConnected||pager.closest('[hidden]'))return;
        if(offset===0)route.replaceChildren();
        renderStops(page.stops);
        offset=page.next_offset;
        const next=pager.querySelector('button');
        if(offset===null)pager.hidden=true;else next.textContent='Load more stops';
      },'quiet');
    }
    const area=node('div',undefined,'travel-actions');
    card.append(area);
    const change=verb=>request(api+'/'+item.id+'/'+verb,'POST',{revision:item.revision});
    const reload=async verb=>{
      const seq=current();
      await change(verb);
      if (seq===current()) await workshop();
    };
    if (['ready','invited'].includes(item.state)) {
      const replace=item.state==='invited';
      action(replace?'Replace code':'Pass it onward',area,async()=>{
        if (replace && !confirm('Replace the existing invitation? Its code will stop working.')) return;
        const result=await change('pass');
        if (area.isConnected && !area.closest('[hidden]')) invitation(area,result);
      },'primary');
      if (replace) action('Withdraw invitation',area,()=>reload('withdraw'),'quiet');
    }
    if(item.deadline && item.state!=='submitted'){
      const deadline=new Date(item.deadline*1000);
      area.append(node('p','Current handoff deadline: '+deadline.toLocaleString()+'. An expired turn can be recovered.','homecoming-muted'));
    }
    if(item.can_renew)action('Extend my turn by 14 days',area,()=>reload('renew'),'quiet');
    if(item.can_recover)action('Recover journey',area,async()=>{
      if(confirm('Recover this expired handoff? Any unfinished writing stays private with its author.'))await reload('recover');
    },'secondary');
    if (item.state==='play') {
      area.append(node('p','Try the activity offline, then log a completed play session. Your reflection stays private.'));
      action('Open activity',area,()=>detail(tip.id),'primary');
    }
    if (item.state==='reinvent') {
      action('Reinvent for this journey',area,async()=>{
        const seq=current(),id=encodeURIComponent(tip.id);
        const [source,context]=await Promise.all([request('/experiences/'+id),request('/local/experiences/'+id+'/origin')]);
        if(seq===current()) openCreate(source,false,context,null,item.id);
      },'primary');
    }
    if (['play','reinvent','draft'].includes(item.state)) {
      action('Pass it along unchanged',area,async()=>{
        if(!confirm('Pass the approved activity without a new variation? Any linked writing becomes a private independent draft.'))return;
        const result=await change('pass-along');
        if(area.isConnected && !area.closest('[hidden]'))invitation(area,result);
      });
    }
    if (['play','reinvent','draft','expired'].includes(item.state)) {
      action('Release my turn',area,async()=>{
        if(confirm('Release the turn to its previous custodian? Any unfinished writing remains in your private drafts.')) await reload('release');
      },'quiet');
    }
    if (item.state==='draft') action('Open private drafts',area,guide.landing,'primary');
    if (item.state==='submitted') area.append(node('p','Check Awaiting review below for updates. Your version joins this route after approval.'));
    return card;
  }

  function collection() {
    const panel=node('section',undefined,'journeys');
    const intro=node('div',undefined,'travel-intro'),copy=node('div');
    copy.append(node('p','HOUSEHOLD JOURNEYS','eyebrow'),node('h2','Traveling experiences'),
      node('p','One idea, a life of its own. Homecoming celebrates approved reinventions without ending the journey. Start from an approved submission or enter a code from another household on this installation.'));
    const image=art({id:'sound-map'});
    intro.append(copy,image);
    panel.append(intro);
    receive(panel);
    const list=node('div',undefined,'route-list');
    list.setAttribute('aria-live','polite');
    panel.append(list);
    request(api).then(items=>list.replaceChildren(...items.map(timeline)))
      .catch(error=>{list.textContent=error.message;});
    return panel;
  }
  return {collection,startPanel};
}
