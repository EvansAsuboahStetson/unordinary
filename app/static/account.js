const $=s=>document.querySelector(s);
async function call(path,method='GET',body){
  const r=await fetch('/api/household'+path,{method,headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Check your account details and try again.');
  return data;
}
function status(text){$('#account-status').textContent=text;}
async function initialize(){
  try{
    const data=await call('/session');
    if(!data.enabled){$('#account-title').textContent='Local legacy workspace';$('#account-intro').textContent='Household sign-in is disabled on this legacy pilot.';$('#account-actions').hidden=false;$('#account-logout').hidden=true;return;}
    if(data.household){$('#account-title').textContent='Hello, '+data.household.username+'.';$('#account-intro').textContent='You are signed in to your household.';$('#account-actions').hidden=false;return;}
    $('#account-login').hidden=false;
  }catch(e){status(e.message);}
}
$('#account-login').addEventListener('submit',async e=>{
  e.preventDefault();const form=e.currentTarget,btn=form.querySelector('button');if(btn.disabled)return;
  const username=form.elements.username.value,password=form.elements.password.value;
  btn.disabled=true;status('Signing in…');
  try{await call('/login','POST',{username,password});form.reset();location.assign('/');}
  catch(error){status(error.message);}
  finally{btn.disabled=false;}
});
$('#account-logout').addEventListener('click',async e=>{
  const btn=e.currentTarget;btn.disabled=true;
  try{await call('/logout','POST',{});location.replace('/account');}
  catch(error){status(error.message);btn.disabled=false;}
});
initialize();
