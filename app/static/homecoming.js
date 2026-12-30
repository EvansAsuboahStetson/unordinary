// The creator's private, visibility-checked return story. No copied video or journal data.
const api='/household/homecomings';
export function homecomingController({request,node,button,art,show,current,detail,workshop}){
  const banner=document.querySelector('#homecoming-banner'),page=document.querySelector('#homecoming');
  let bannerEpoch=0;
  const path=id=>api+'/'+encodeURIComponent(id);
  function numberLine(item){
    return item.title+' traveled through '+item.households+' households and inspired '+item.reinventions+' new '+(item.reinventions===1?'experience.':'experiences.');
  }
  function invite(item){
    const card=node('article',undefined,'homecoming-invitation');
    card.append(node('p',item.unread?'A LITTLE SURPRISE FROM YOUR JOURNEY':'THE JOURNEY CONTINUES IN YOUR MEMORIES','eyebrow'),
      node('h2',item.unread?'Your idea has come home!':item.title+' has come home.'),
      node('p',numberLine(item)),node('p','Discover how your idea evolved.'));
    if(item.saved)card.append(node('p','Saved to your private keepsakes.','homecoming-muted'));
    card.append(button('View my Homecoming',()=>open(item.id),'primary'));
    return card;
  }
  async function refreshBanner(){
    const epoch=++bannerEpoch,seq=current();
    banner.hidden=true;banner.replaceChildren();
    try{
      const items=await request(api);
      if(epoch!==bannerEpoch||seq!==current())return;
      const unread=items.filter(x=>x.unread);
      if(unread.length){
        banner.append(invite(unread[0]));
        if(unread.length>1)banner.append(button('See all '+unread.length+' new Homecomings',workshop,'quiet'));
        banner.hidden=false;
      }
    }catch{
      // Discovery still works; My collection offers another chance to load.
    }
  }
  function collection(){
    const section=node('section',undefined,'homecoming-collection');
    section.append(node('h2','Homecomings'),node('p','The ideas that made their way back to your household. Keepsakes are private.','homecoming-muted'));
    const list=node('div',undefined,'homecoming-list');
    list.setAttribute('aria-live','polite');section.append(list);
    async function load(){
      list.replaceChildren(node('p','Loading Homecomings…'));
      try{
        const items=await request(api);
        if(!section.isConnected)return;
        list.replaceChildren(...items.map(invite));
        if(!items.length)list.append(node('p','When one of your traveling experiences returns, its story will appear here.','empty'));
      }catch(error){
        if(section.isConnected)list.replaceChildren(node('p',error.message),button('Retry Homecomings',load));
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
    area.append(node('h2','Look how it changed.'),node('p','Compare the currently approved original and final versions. Only visible activities are included; this is not an archived copy.','homecoming-muted'));
    const headings=node('div',undefined,'homecoming-pair');
    for(const [label,x] of [['The original',item.original],['The evolved experience',item.final]]){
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
    hero.append(node('p','BACK WHERE IT BEGAN','eyebrow'),node('h1','Your idea has come home!'),node('p',numberLine(item)),
      node('p','You started with an idea. Other households made it their own.'));
    const route=node('ol',undefined,'homecoming-story');
    route.setAttribute('aria-label','Approved journey in order');
    for(const [i,stop] of item.stops.entries()){
      const cell=node('li');
      cell.append(node('span',String(i+1),'homecoming-number'),node('p',i===0?'Your original':i===item.stops.length-1?'The final stop':'A new variation','eyebrow'),node('h3',stop.title));
      if(stop.change)cell.append(node('p',stop.change));
      cell.append(button('Open activity',()=>detail(stop.id),'quiet'));route.append(cell);
    }
    const story=node('section',undefined,'homecoming-section');story.append(node('h2','The journey'),route);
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
