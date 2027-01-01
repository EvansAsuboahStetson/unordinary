import { boundFetch } from './household-context.js';
// Local, adult-managed video demonstrations. No autoplay or public uploads.
export let uploadsEnabled = false;
export function configureVideoUploads(enabled) {
  uploadsEnabled = enabled === true;
}
const MAX_BYTES = 20 * 1024 * 1024;
const types = new Set(['video/mp4', 'video/quicktime', 'video/webm', 'application/octet-stream']);
const titles = {tried:'We tried it', demonstration:'Show how it works', remix:'Show your reinvention'};
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
function action(text, fn, cls='secondary') {
  const b=el('button',text,cls); b.type='button'; b.addEventListener('click',fn); return b;
}
async function call(url, options) {
  const response=await boundFetch(url, options);
  if (!response.ok) {
    const result=await response.json().catch(()=>({}));
    throw new Error(typeof result.detail==='string' ? result.detail : 'Video request failed. Please try again.');
  }
  return response.json();
}
export function validateVideo(file, confirmed) {
  if(!file||!confirmed)throw new Error('Choose a video and confirm the privacy guidance.');
  if(file.size===0||file.size>MAX_BYTES)throw new Error('Video must be nonempty and 20 MB or less.');
  if(!types.has(file.type)&&!(/\.(mp4|mov|webm)$/i.test(file.name)))throw new Error('Choose an MP4, MOV or WebM video.');
}
export async function uploadVideo(id, file, confirmed){
  validateVideo(file,confirmed);
  const type=types.has(file.type)?file.type:'application/octet-stream';
  return call('/api/local/videos/'+encodeURIComponent(id),{method:'PUT',headers:{'Content-Type':type,'X-Adult-Confirmation':'yes'},body:file});
}
export function videoPanel(experience) {
  const expectedKind=experience.status==='editorial'?'tried':experience.parent_id?'remix':'demonstration';
  const root=el('section',undefined,'video-panel');
  root.hidden=!uploadsEnabled;
  root.setAttribute('aria-label','Private video demonstration');
  const url='/api/local/videos/'+encodeURIComponent(experience.id);
  const heading=el('div',undefined,'video-heading');
  heading.append(el('p','WATCH · TRY · REINVENT','eyebrow'),el('h3',titles[expectedKind]),el('span','Your household can watch. A moderator can also see a clip attached to a submission they review.','video-private'));
  const status=el('p','Loading video…','video-status'); status.setAttribute('role','status');
  const view=el('div',undefined,'video-view');
  const editor=el('div',undefined,'video-editor'); editor.hidden=true;
  const intro=el('p','A short, silent demonstration makes the steps easier to understand. Show the objects and hands, not faces, voices, names, addresses or identifying details.');
  const rules=el('p','MP4, MOV or WebM · 1–60 seconds · up to 20 MB. Audio and source metadata are removed.','video-rules');
  const label=el('label','Choose a demonstration video'); const input=el('input'); input.type='file';
  input.accept='video/mp4,video/quicktime,video/webm,.mp4,.mov,.webm'; label.append(input);
  const confirmation=el('label',undefined,'video-confirmation'); const consent=el('input'); consent.type='checkbox';
  confirmation.append(consent,el('span','I am an adult and confirm this clip has no identifying details or people who have not agreed to be recorded.'));
  const selected=el('p',undefined,'video-rules');
  const upload=action('Save private video',async()=>perform(async()=>{
    const file=input.files[0];
    const result=await uploadVideo(experience.id,file,consent.checked);
    data=result;input.value='';consent.checked=false;selected.textContent='';render();
    status.textContent='Video saved privately. You can watch, replace or remove it.';
  },'Uploading and processing…'),'primary');
  const cancel=action('Cancel',()=>{input.value='';consent.checked=false;selected.textContent='';editor.hidden=true;status.textContent='';sync();add.focus();},'quiet');
  const add=action('Add private video',()=>{editor.hidden=false;status.textContent='';input.focus();});
  const remove=action('Remove video',async()=>{
    if(!window.confirm('Remove this saved video?'))return;
    await perform(async()=>{
      await call(url,{method:'DELETE',headers:{'X-Adult-Confirmation':'yes'}});
      data={...data,video:null,withdrawable:false};render();status.textContent='Video removed.';
    },'Removing video…');
  },'quiet');
  const retry=action('Retry loading video',()=>load());
  const controls=el('div',undefined,'video-controls');controls.append(add,remove,retry);
  const buttons=el('div',undefined,'video-controls');buttons.append(upload,cancel);
  editor.append(intro,rules,label,selected,confirmation,buttons);
  root.append(heading,view,controls,editor,status);
  let data=null, busy=false;
  function sync(){
    const file=input.files[0];upload.disabled=busy||!consent.checked||!file||file.size===0||file.size>MAX_BYTES;
    for(const b of [input,consent,add,remove,cancel,retry])b.disabled=busy;
  }
  input.addEventListener('change',()=>{
    const f=input.files[0]; selected.textContent=f?f.name+' · '+(f.size/1024/1024).toFixed(1)+' MB':'';
    status.textContent=f&&f.size>MAX_BYTES?'This file exceeds the 20 MB limit. Trim it on your device first.':'';sync();
  });
  consent.addEventListener('change',sync);
  function render(){
    root.hidden=!uploadsEnabled&&!data?.video;
    const previous=view.querySelector('video'); if(previous){previous.pause();previous.removeAttribute('src');previous.load();}
    view.replaceChildren(); editor.hidden=true; retry.hidden=true;add.hidden=!uploadsEnabled||!data||data.editable===false;remove.hidden=!data?.video||(data.editable===false&&!data.withdrawable);
    remove.textContent=data?.withdrawable?'Withdraw private video':'Remove video';
    add.textContent=data?.video?'Replace video':'Add private video';
    if(data?.video){
      const player=el('video'); player.controls=true;player.playsInline=true;player.preload='metadata';
      player.setAttribute('aria-label',titles[expectedKind]+' video');
      player.src=url+'/content?version_id='+encodeURIComponent(data.video.version_id);
      player.addEventListener('error',()=>{status.textContent='Playback failed. Try loading the clip again.';});
      view.append(player,el('p',Math.round(data.video.duration)+' sec · Silent demonstration · Written instructions remain available.','video-rules'));
    }else if(data){
      const empty=el('div',undefined,'video-empty');empty.append(el('span','▶','video-icon'),el('p','No private video has been added.'));view.append(empty);
    }
    if(data?.editable===false)view.append(el('p',data.private_to_other?'This demonstration is private to another household.':(data.withdrawable?'Reviewed video replacement is locked. You can withdraw the private clip immediately.':'This reviewed video is locked. An administrator must unpublish the activity before it can change.'),'video-rules'));
    sync();
  }
  async function perform(fn, working){
    busy=true;root.setAttribute('aria-busy','true');status.textContent=working;sync();
    try{await fn();}catch(error){status.textContent=error.message||'Could not complete the request.';}finally{busy=false;root.setAttribute('aria-busy','false');sync();}
  }
  async function load(){
    await perform(async()=>{data=await call(url);render();status.textContent='';},'Loading video…');
    if(!data){retry.hidden=false;add.hidden=true;remove.hidden=true;}
  }
  add.hidden=true;remove.hidden=true;retry.hidden=true;sync();load();
  return root;
}
