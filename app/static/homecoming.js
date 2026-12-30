// The creator's private, visibility-checked return story. No copied video or journal data.
const api='/household/homecomings';
export function homecomingController({request,node,button,art,show,current,detail,workshop}){
  const banner=document.querySelector('#homecoming-banner'),page=document.querySelector('#homecoming');
  let bannerEpoch=0;
  const path=id=>api+'/'+encodeURIComponent(id);
  function numberLine(item){
    return item.title+' traveled through '+item.households+' households and inspired '+item.reinventions+' new '+(item.reinventions===1?'experience.':'experiences.');
  }
  function heading(item){
    if(item.kind==='inspired')return 'Your idea inspired someone!';
    if(item.kind==='anniversary')return item.ordinal===1?'An anniversary for your idea!':item.ordinal+' years of your idea!';
    if(item.kind==='legacy')return 'Your original Homecoming';
    return 'Your idea has come home!';
  }
  function contextLine(item){
    if(item.kind==='legacy')return 'This keepsake records your earlier return. The journey can continue.';
    if(item.kind==='anniversary'&&item.legacy_start)return 'Celebrating time since journey tracking began, not the original start date.';
    return 'A moment in your idea’s story. Homecoming does not end its journey.';
  }
  function invite(item){
    const card=node('article',undefined,'homecoming-invitation');
    card.append(node('p',item.unread?'A LITTLE SURPRISE FROM YOUR JOURNEY':'THE JOURNEY CONTINUES IN YOUR MEMORIES','eyebrow'),
      node('h2',heading(item)),
      node('p',numberLine(item)),node('p',contextLine(item)));
    if(item.saved)card.append(node('p','Saved to your private keepsakes.','homecoming-muted'));
    card.append(button('View my Homecoming',()=>open(item.id),'primary'));
    return card;
  }
  async function refreshBanner(){
    const epoch=++bannerEpoch,seq=current();
    banner.hidden=true;banner.replaceChildren();
    try{
      await request(api+'/refresh','POST');
      const unread=await request(api+'?unread=true');
      if(epoch!==bannerEpoch||seq!==current())return;
      if(unread.length){
        banner.append(invite(unread[0]));
        if(unread.length>1)banner.append(button('See more Homecomings',workshop,'quiet'));
        banner.hidden=false;
      }
    }catch{
      // Discovery still works; My collection offers another chance to load.
    }
  }
  function collection(){
    const section=node('section',undefined,'homecoming-collection');
    section.append(node('h2','Homecomings'),node('p','Milestones in the lives of your ideas. Your keepsakes are private.','homecoming-muted'));
    const list=node('div',undefined,'homecoming-list');
    list.setAttribute('aria-live','polite');section.append(list);
    let offset=0;
    async function load(){
      if(offset===0)list.replaceChildren(node('p','Loading Homecomings…'));
      try{
        if(offset===0)await request(api+'/refresh','POST');
        const items=await request(api+'?offset='+offset);
        if(!section.isConnected||section.closest('[hidden]'))return;
        if(offset===0)list.replaceChildren();
        list.querySelector('.homecoming-more')?.remove();
        list.append(...items.map(invite));
        if(offset===0&&!items.length)list.append(node('p','When someone contributes an approved traveling reinvention, its celebration will appear here.','empty'));
        offset+=items.length;
        if(items.length===25){const more=node('div',undefined,'homecoming-more');more.append(button('Load more Homecomings',load,'quiet'));list.append(more);}
      }catch(error){
        if(section.isConnected&&!section.closest('[hidden]')){
          if(offset===0)list.replaceChildren(node('p',error.message),button('Retry Homecomings',load));
          else {list.querySelector('.homecoming-more')?.remove();const retry=node('div',undefined,'homecoming-more');retry.append(node('p',error.message),button('Retry',load));list.append(retry);}
        }
      }
    }
    // The section is inserted synchronously by the caller.
    Promise.resolve().then(load);
    return section;
  }
  function value(x,key){
    if(key==='players')return x.min_players+'–'+x.max_players+' people';
    if(key==='minutes')return x.minutes+' min';
    if(key==='materials')return x.materials.length?x.materials.join(', '):'No materials';
    if(key==='suitability'){
      const s=x.suitability;
      return s?[s.age_bands.join(', '),s.prep_minutes+' min setup',s.seated?'Seated option':'No seated option specified',s.adaptation].filter(Boolean).join(' · '):'Not specified';
    }
    return x[key];
  }
  function comparison(item){
    const area=node('section',undefined,'homecoming-compare');
    area.append(node('h2','Look how it changed.'),node('p','Compare the original with the approved version at this milestone, not the latest tip. Only currently visible activities are included; this is not an archived copy.','homecoming-muted'));
    const headings=node('div',undefined,'homecoming-pair');
    for(const [label,x] of [['The original',item.original],['At this milestone',item.final]]){
      const cell=node('div');cell.append(art(x),node('p',label,'eyebrow'),node('h3',x.title));headings.append(cell);
    }
    area.append(headings);
    for(const [key,label] of [['title','Name'],['description','Idea'],['category','Category'],['mood','Mood'],['setting','Setting'],['minutes','Play time'],['players','Players'],['materials','Materials'],['steps','Instructions'],['safety','Safety'],['suitability','Suitability']]){
      const a=value(item.original,key),b=value(item.final,key);
      const row=node('div',undefined,'homecoming-field');
      const heading=node('h3',label);
      if(JSON.stringify(a)!==JSON.stringify(b))heading.append(node('span','Changed','homecoming-changed'));
      row.append(heading);
      const pair=node('div',undefined,'homecoming-pair');
      for(const [name,v] of [['Original',a],['Evolved',b]]){
        const cell=node('div');cell.append(node('small',name,'homecoming-muted'));
        if(Array.isArray(v)){const steps=node('ol');for(const step of v)steps.append(node('li',step));cell.append(steps);}
        else cell.append(node('p',String(v)));
        pair.append(cell);
      }
      row.append(pair);area.append(row);
    }
    return area;
  }
  async function open(id){
    const seq=show('homecoming');
    page.replaceChildren(node('p','Opening your Homecoming…'));
    let item;
    try{item=await request(path(id));}
    catch(error){if(seq===current())page.replaceChildren(node('p',error.message),button('Back to my collection',workshop));return;}
    if(seq!==current())return;
    const hero=node('section',undefined,'homecoming-reveal');
    hero.append(node('p','A LIFE OF ITS OWN','eyebrow'),node('h1',heading(item)),node('p',numberLine(item)),node('p',contextLine(item)));
    const route=node('ol',undefined,'homecoming-story');
    route.setAttribute('aria-label','Approved journey in order');
    function appendStops(stops){
      for(const stop of stops){
        const cell=node('li');
        cell.append(node('span',String(stop.position+1),'homecoming-number'),node('p',stop.position===0?'Your original':stop.position===item.reinventions?'At this milestone':'A new variation','eyebrow'),node('h3',stop.title));
        if(stop.change)cell.append(node('p',stop.change));
        cell.append(button('Open activity',()=>detail(stop.id),'quiet'));route.append(cell);
      }
    }
    appendStops(item.stops);
    const story=node('section',undefined,'homecoming-section');story.append(node('h2','The journey so far'),route);
    let nextOffset=item.next_offset;
    if(nextOffset!==null){
      const more=button('Load more stops',async()=>{
        const next=await request(path(id)+'/stops?offset='+nextOffset);
        if(seq!==current())return;
        appendStops(next.stops);nextOffset=next.next_offset;
        if(nextOffset===null)more.hidden=true;
      },'quiet');story.append(more);
    }
    const ending=node('section',undefined,'homecoming-ending');
    ending.append(node('h2','Make a new memory with it.'),node('p',item.tried_final?'You have logged a completed play session for this experience.':'Try the evolved activity offline, and record a play session when you are done.'));
    ending.append(button('Try the evolved experience',()=>detail(item.final.id),'primary'));
    const status=node('p');status.setAttribute('role','status');
    let saved=item.saved;
    const save=button(saved?'Remove keepsake':'Save private keepsake',async()=>{
      try{
        const next=await request(path(id)+'/keepsake',saved?'DELETE':'PUT');
        saved=next.saved;save.textContent=saved?'Remove keepsake':'Save private keepsake';
        status.textContent=saved?'Saved in My collection.':'Removed from your private keepsakes.';
      }catch(error){status.textContent=error.message;}
    });
    ending.append(save,node('p','Your keepsake links to approved versions. If an activity is withdrawn, its story is no longer available.','homecoming-muted'),status);
    page.replaceChildren(button('← Back to my collection',workshop,'quiet'),hero,story,comparison(item),ending);
    if(item.unread){
      const notice=node('p');notice.setAttribute('role','status');hero.append(notice);
      async function acknowledge(){
        try{await request(path(id)+'/seen');if(seq===current())notice.replaceChildren();}
        catch(error){
          if(seq===current())notice.replaceChildren(node('span','Could not mark this Homecoming as read. '),button('Retry acknowledgement',acknowledge,'quiet'));
        }
      }
      await acknowledge();
    }
  }
  return {refreshBanner,collection,open};
}
