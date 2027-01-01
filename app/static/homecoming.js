// The creator's private, visibility-checked return story. No copied video or journal data.
import { milestoneLabel } from './living-ui.mjs';
const api='/household/homecomings';
export function homecomingController({request,node,button,art,show,current,detail,workshop,myIdeas}){
  const banner=document.querySelector('#homecoming-banner'),page=document.querySelector('#homecoming');
  let bannerEpoch=0;
  const path=id=>api+'/'+encodeURIComponent(id);
  function numberLine(item){
    return item.title+' traveled through '+item.households+' households and inspired '+item.reinventions+' new '+(item.reinventions===1?'experience.':'experiences.');
  }
  function heading(item){
    if(item.kind==='inspired')return 'Your idea inspired someone!';
    if(item.kind==='anniversary')return item.legacy_start?'Another year to remember':item.ordinal===1?'An anniversary for your idea!':item.ordinal+' years of your idea!';
    if(item.kind==='legacy')return 'Your original Homecoming';
    return 'Your idea has come home!';
  }
  function contextLine(item){
    if(item.kind==='legacy')return 'A memory from the earlier return of your idea.';
    if(item.kind==='anniversary'&&item.legacy_start)return 'Celebrating time since journey tracking began, not the original start date.';
    return 'Every reinvention is another chapter. Homecoming is a moment to remember, not the end.';
  }
  function decoration(){
    const image=node('img',undefined,'homecoming-art');
    image.src='/static/art/homecoming-letter.svg';
    image.alt='';image.decoding='async';image.loading='lazy';
    return image;
  }
  function stamp(item){
    const date=new Date(item.returned_at);
    const formatted=Number.isFinite(date.getTime())?new Intl.DateTimeFormat(undefined,{month:'short',day:'numeric',year:'numeric'}).format(date):'';
    return milestoneLabel(item)+(formatted?' · '+formatted:'');
  }
  function tone(item){
    return item.kind==='anniversary'?'anniversary':item.kind==='milestone'?'milestone':item.kind==='legacy'?'legacy':'inspired';
  }
  function invite(item){
    const card=node('article',undefined,'homecoming-invitation');
    card.dataset.kind=tone(item);
    const copy=node('div',undefined,'homecoming-invitation-copy');
    copy.append(node('p',stamp(item),'eyebrow'),
      node('h2',item.title,'homecoming-idea-title'),
      node('p',heading(item),'homecoming-celebration-title'),
      node('p',numberLine(item)),node('p',item.kind==='anniversary'&&item.legacy_start?'Since journey tracking began.':'A little moment in a continuing story.','homecoming-muted'));
    if(item.saved)copy.append(node('p','Saved to your private keepsakes.','homecoming-muted'));
    if(item.unread)copy.append(node('span','New celebration','homecoming-new'));
    const reveal=button('See what it became',()=>open(item.id),'primary');
    reveal.setAttribute('aria-label','See what it became: '+item.title+' — '+milestoneLabel(item));
    copy.append(reveal);
    card.append(copy,decoration());
    return card;
  }
  async function refreshBanner(){
    const epoch=++bannerEpoch,seq=current();
    banner.hidden=true;banner.replaceChildren();
    try{
      const refreshed=await request(api+'/refresh','POST');
      const unread=await request(api+'?unread=true');
      if(epoch!==bannerEpoch||seq!==current())return;
      if(unread.length){
        const item=unread[0],copy=node('div');
        copy.append(node('strong',heading(item)),node('p',numberLine(item)));
        const reveal=button('See what it became',()=>open(item.id),'primary');
        reveal.setAttribute('aria-label','See what it became: '+item.title+' — '+milestoneLabel(item));
        banner.append(decoration(),copy,reveal);
        banner.hidden=false;
      }else if(refreshed.first_play){
        const played=refreshed.first_play,copy=node('div');
        copy.append(node('strong','Another family played your rule!'),node('p',played.title));
        async function acknowledge(openActivity){
          await request(api+'/first-play/'+encodeURIComponent(played.id)+'/seen','POST');
          if(epoch!==bannerEpoch||seq!==current())return;
          banner.hidden=true;
          banner.replaceChildren();
          if(openActivity)await detail(played.id);
          else {
            document.querySelector('#main').focus({preventScroll:true});
            await refreshBanner();
          }
        }
        banner.append(decoration(),copy,button('Open your activity',()=>acknowledge(true),'secondary'),
          button('Dismiss',()=>acknowledge(false),'quiet'));
        banner.hidden=false;
      }
    }catch{
      // Discovery still works; My collection offers another chance to load.
    }
  }
  function collection(){
    const section=node('section',undefined,'homecoming-collection');
    section.append(node('h2','Little surprises from your journeys'),node('p','Your celebrations and private keepsakes.','homecoming-muted'));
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
        if(offset===0&&!items.length)list.append(node('p','Imagine your two-roll cup game comes back with a new rule: switch hands for the second roll. Send one of your approved ideas to see what another household changes.','empty'),button('Go to my ideas',myIdeas,'quiet'));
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
      return s?[s.age_bands.join(', '),s.prep_minutes==null?'Setup time not specified':s.prep_minutes+' min setup',s.seated?'Seated option':'No seated option specified',s.adaptation].filter(Boolean).join(' · '):'Not specified';
    }
    return x[key];
  }
  function comparison(item){
    const area=node('section',undefined,'homecoming-compare');
    area.append(node('h2','Look how it changed.'),node('p','Here is how the currently approved versions compare at this milestone.','homecoming-muted'));
    const headings=node('div',undefined,'homecoming-pair');
    for(const [label,x] of [['The original',item.original],['At this milestone',item.final]]){
      const cell=node('div');cell.append(art(x),node('p',label,'eyebrow'),node('h3',x.title));headings.append(cell);
    }
    area.append(headings);
    const changed=node('div',undefined,'homecoming-changes');
    const full=node('details',undefined,'homecoming-full-comparison');
    full.append(node('summary','View full comparison'));
    for(const [key,label] of [['title','Name'],['description','Idea'],['category','Category'],['mood','Mood'],['setting','Setting'],['minutes','Play time'],['players','Players'],['materials','Materials'],['steps','Instructions'],['safety','Safety'],['suitability','Suitability']]){
      const a=value(item.original,key),b=value(item.final,key);
      const row=node('div',undefined,'homecoming-field');
      const heading=node('h3',label);
      const differs=JSON.stringify(a)!==JSON.stringify(b);
      if(differs)heading.append(node('span','Changed','homecoming-changed'));
      row.append(heading);
      const pair=node('div',undefined,'homecoming-pair');
      for(const [name,v] of [['Original',a],['Evolved',b]]){
        const cell=node('div');cell.append(node('small',name,'homecoming-muted'));
        if(Array.isArray(v)){const steps=node('ol');for(const step of v)steps.append(node('li',step));cell.append(steps);}
        else cell.append(node('p',String(v)));
        pair.append(cell);
      }
      row.append(pair);
      // Changed fields appear first; the rest remain in the full comparison.
      (differs?changed:full).append(row);
    }
    if(!changed.childNodes.length)changed.append(node('p','No visible field differences at this milestone.','homecoming-muted'));
    area.append(changed,full,node('p','Only visible approved activities are included; this is not an archived copy.','homecoming-muted'));
    return area;
  }
  async function open(id){
    const seq=show('homecoming');
    page.replaceChildren(node('p','Opening your Homecoming…'));
    let item;
    try{item=await request(path(id));}
    catch(error){if(seq===current())page.replaceChildren(node('p',error.message),button('Back to Homecomings',workshop));return;}
    if(seq!==current())return;
    const view=activity=>detail(activity,{label:'Homecoming',back:()=>open(id)});
    const hero=node('section',undefined,'homecoming-reveal');
    hero.dataset.kind=tone(item);
    const heroCopy=node('div',undefined,'homecoming-reveal-copy');
    const title=node('h1',item.title);title.tabIndex=-1;
    heroCopy.append(node('p',stamp(item),'eyebrow'),title,node('p',numberLine(item)));
    const letter=node('div',undefined,'opening-letter');
    letter.setAttribute('aria-hidden','true');
    letter.append(node('span','♥'));
    hero.append(heroCopy,letter);
    const route=node('ol',undefined,'homecoming-story');
    route.setAttribute('aria-label','Approved journey in order');
    function appendStops(stops){
      for(const stop of stops){
        const cell=node('li');
        cell.style.setProperty('--order',Math.min(stop.position,5));
        cell.append(node('span',String(stop.position+1),'homecoming-number'),node('p',stop.position===0?'Your original':stop.position===item.reinventions?'At this milestone':'A new variation','eyebrow'),node('h3',stop.title));
        if(stop.country)cell.append(node('p',new Intl.DisplayNames(undefined,{type:'region'}).of(stop.country),'eyebrow'));
        if(stop.change)cell.append(node('p',stop.change));
        const openActivity=button('Open activity',()=>view(stop.id),'quiet');
        openActivity.setAttribute('aria-label','Open activity: '+stop.title);
        cell.append(openActivity);route.append(cell);
      }
    }
    appendStops(item.stops);
    const story=node('section',undefined,'homecoming-section');story.append(node('h2','Game Passport'),route);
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
    ending.append(node('p',heading(item),'homecoming-celebration-title'),node('p',contextLine(item)),node('h2','Make a new memory with it.'),node('p',item.tried_final?'You have logged a completed play session for this experience.':'Try the evolved activity offline, and record a play session when you are done.'));
    let firstReturn;
    if(item.kind==='inspired'){
      firstReturn=node('section',undefined,'homecoming-section');
      const pair=node('div',undefined,'homecoming-pair');
      for(const [label,rule] of [['Your rule',item.original.description],['Their twist',item.stops.find(stop=>stop.position===1)?.change||item.final.description]]){
        const cell=node('div');
        cell.append(node('h2',label),node('p',rule));
        pair.append(cell);
      }
      firstReturn.append(pair,button('Play the new version',()=>view(item.final.id),'primary'));
    }else{
      ending.append(button('Play the new version',()=>view(item.final.id),'primary'));
    }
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
    page.replaceChildren(button('← Back to Homecomings',workshop,'quiet'),hero,...(firstReturn?[firstReturn]:[]),story,comparison(item),ending);
    title.focus({preventScroll:true});
    if(item.unread){
      const notice=node('p');notice.setAttribute('role','status');heroCopy.append(notice);
      async function acknowledge(){
        try{
          await request(path(id)+'/seen','POST');
          if(seq===current()){
            notice.remove();
            banner.hidden=true;
            banner.replaceChildren();
          }
        }
        catch(error){
          if(seq===current())notice.replaceChildren(node('span','Could not mark this Homecoming as read. '),button('Try again',acknowledge,'quiet'));
        }
      }
      await acknowledge();
    }
  }
  return {refreshBanner,collection,open};
}
