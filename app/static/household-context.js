// Pin the view to the household it was opened for. Not a credential.
let expected=null,invalidated=false;
export function bindHousehold(account){expected=account?.id||null;}
let pauseBox=null;
function pause(){
  if(pauseBox||invalidated)return;
  const main=document.querySelector('main');
  if(!main)return;
  main.hidden=true;main.inert=true;
  const box=document.createElement('section'),title=document.createElement('h1'),link=document.createElement('a'),hint=document.createElement('p');
  title.textContent='Sign in again to continue';
  hint.textContent='Keep this tab open. Sign in to the same household in a new tab, then return here to finish your rule.';
  link.href='/';link.target='_blank';link.rel='noopener';link.textContent='Sign in in a new tab';
  box.setAttribute('role','alert');box.append(title,hint,link);main.before(box);pauseBox=box;
  const nav=document.querySelector('header');if(nav)nav.hidden=true;
}
function resume(){
  if(!pauseBox||invalidated)return;
  pauseBox.remove();pauseBox=null;
  const main=document.querySelector('main');main.hidden=false;main.inert=false;
  const nav=document.querySelector('header');if(nav)nav.hidden=false;
}
function invalidate(){
  if(invalidated)return;
  invalidated=true;pauseBox?.remove();pauseBox=null;
  for(const player of document.querySelectorAll('video')){player.pause();player.removeAttribute('src');player.load();}
  const main=document.querySelector('main');
  if(main){
    const box=document.createElement('section'),h=document.createElement('h1'),p=document.createElement('p'),a=document.createElement('a');
    h.textContent='Household changed';p.textContent='This tab is no longer connected to the household you opened it for. Reopen Unordinary to continue.';
    a.href='/';a.textContent='Reopen Unordinary';box.setAttribute('role','alert');box.append(h,p,a);main.hidden=true;main.inert=true;main.replaceChildren();main.before(box);
  }
  const nav=document.querySelector('header');if(nav)nav.hidden=true;
}
export async function boundFetch(url,options={}){
  if(invalidated)throw Error('Household changed. Reopen Unordinary.');
  const headers=new Headers(options.headers||{});
  if(expected)headers.set('X-Household-Context',expected);
  const r=await fetch(url,{...options,headers});
  if(invalidated)throw Error('Household changed. Reopen Unordinary.');
  if(expected&&r.headers.get('X-Household-Context-Changed')==='1'){
    invalidate();throw Error('Household changed. Reopen Unordinary.');
  }
  if(expected&&r.status===401){pause();throw Error('Sign in again, then retry.');}
  return r;
}
let checking=false;
async function check(){
  if(!expected||invalidated||checking||document.hidden)return;
  checking=true;
  try{
    const r=await fetch('/api/household/session',{cache:'no-store'});
    if(r.ok){const s=await r.json();if(!s.household)pause();else if(s.household.id!==expected)invalidate();else resume();}
    else if(r.status===401)pause();
  }catch{/* Request failure is not evidence of an account switch. */}
  finally{checking=false;}
}
window.addEventListener('focus',check);
window.addEventListener('pageshow',check);
document.addEventListener('visibilitychange',check);
