// Shared presentation for the experience page and authenticated review queue.
function el(tag,text,cls){
  const n=document.createElement(tag);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
}
export function sourceMessage(origin){
  if(!origin||origin.status==='source_hidden')return 'The source is no longer visible.';
  const messages={
    exact_version:'Exact source clip recorded when this reinvention was submitted.',
    no_video_at_creation:'No source video was attached when this reinvention was submitted.',
    legacy:'This reinvention predates video-version tracking. Its original video version is unknown.',
    source_private:'The source video belongs to a private household. Only the approved activity instructions are shared.',
    version_unavailable:'The recorded source clip was replaced or removed. That exact version is no longer available.'
  };
  return (messages[origin.status]||'Source video version unknown.')+(origin.source_text_changed?' The source instructions have also changed.':'');
}
function pane(label,title,media,url,missing){
  const section=el('section',undefined,'dna-pane');
  section.append(el('p',label,'eyebrow'),el('h3',title));
  if(media&&url){
    const video=el('video');video.controls=true;video.playsInline=true;video.preload='metadata';
    video.setAttribute('aria-label',label+' video for '+title);video.src=url;
    const status=el('p',Math.round(media.duration)+' sec · Local demonstration','dna-muted');
    status.setAttribute('role','status');
    video.addEventListener('error',()=>{status.textContent='This clip is unavailable or changed. Refresh to check its status.';});
    section.append(video,status);
  }else section.append(el('p',missing,'dna-no-video'));
  return section;
}
export function comparison(item,origin,media,{sourceUrl,remixUrl,onSource,admin=false,showMedia=true}){
  const wrap=el('section',undefined,'dna-comparison');wrap.setAttribute('aria-label','Reinvention comparison');
  const parent=origin?.source;
  const banner=el('div',undefined,'dna-origin');
  banner.append(el('p','REINVENTED FROM','eyebrow'));
  if(parent&&onSource){
    const link=el('button',parent.title+' →','dna-source-link');link.type='button';link.addEventListener('click',()=>onSource(parent.id));banner.append(link);
  }else banner.append(el('h3',parent?.title||'Source unavailable'));
  if(showMedia)banner.append(el('p',sourceMessage(origin),'dna-muted'));
  wrap.append(banner,el('h3','What changed?'),el('p',item.change_note||'No change explanation recorded.'));
  const details=el('details',undefined,'dna-detail');details.open=admin;
  details.append(el('summary','Compare source and reinvention'));
  const grid=el('div',undefined,'dna-panes');
  const sourceLabel=origin?.status==='exact_version'?'Recorded source':'Current source';
  grid.append(pane(sourceLabel,parent?.title||'Source unavailable',origin?.clip,sourceUrl,parent?'No source video available. Read its instructions below.':'Source not visible.'),
              pane('Reinvention',item.title,media,remixUrl,'No demonstration attached.'));
  if(showMedia)details.append(grid);
  if(parent){
    const info=el('div',undefined,'dna-source-instructions');info.append(el('h4','Source instructions'),el('p',parent.description),el('p','Materials: '+(parent.materials.join(', ')||'Nothing special')));
    const steps=el('ol');for(const step of parent.steps)steps.append(el('li',step));
    info.append(steps,el('p','Safety: '+parent.safety));details.append(info);
  }
  wrap.append(details);return wrap;
}
export function familyTree(items,currentId,onSelect){
  const root=el('ul',undefined,'dna-tree');root.setAttribute('aria-label','Experience family tree');
  const children=new Map();
  for(const item of items){const list=children.get(item.parent_id)||[];list.push(item);children.set(item.parent_id,list);}
  // Iterative traversal protects against deep, user-created remix chains.
  const stack=(children.get(null)||[]).slice().reverse().map(item=>({item,list:root}));
  const visited=new Set();
  while(stack.length){
    const {item,list}=stack.pop();if(visited.has(item.id))continue;visited.add(item.id);
    const li=el('li'),card=el('div',undefined,'dna-node');
    const b=el('button',item.title,'quiet');b.type='button';b.addEventListener('click',()=>onSelect(item.id));
    if(item.id===currentId){b.setAttribute('aria-current','true');card.classList.add('dna-current');}
    card.append(el('p',item.parent_id?'REINVENTION':'ORIGINAL EXPERIENCE','eyebrow'),b);
    if(item.change_note)card.append(el('p',item.change_note,'dna-muted'));
    li.append(card);list.append(li);
    const descendants=children.get(item.id)||[];
    if(descendants.length){const ul=el('ul');li.append(ul);for(const child of descendants.slice().reverse())stack.push({item:child,list:ul});}
  }
  return root;
}
