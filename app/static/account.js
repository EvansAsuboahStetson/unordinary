import { bindHousehold, boundFetch } from './household-context.js';
import {identityConfig} from './identity-config.js';
const $=s=>document.querySelector(s);
async function call(path,method='GET',body){
  const r=await boundFetch('/api/household'+path,{method,headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  const data=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Check your account details and try again.');
  return data;
}
let managed=false;
function status(text){$('#account-status').textContent=text;}
async function initialize(){
  try{
    const [data, identity] = await Promise.all([call('/session'), identityConfig()]);
    managed=identity.provider==='descope';
    if(managed){
      $('#delete-prompt').textContent='Type DELETE to confirm';
      $('#account-intro').textContent='Use the email linked to your household invitation.';
      $('#account-note').textContent='Access is reserved for invited adult household managers.';
      if(!data.household){$('#managed-login').hidden=false;return;}
    }
    bindHousehold(data.household);
    if(!data.enabled){$('#account-title').textContent='Local legacy workspace';$('#account-intro').textContent='Household sign-in is disabled on this legacy pilot.';$('#account-actions').hidden=false;$('#account-logout').hidden=true;return;}
    if(identity.provider==='local' && location.hash==='#reset'){showRecovery(true);return;}
    if(data.household){$('#privacy').hidden=false;$('#account-title').textContent=managed?'Your household':'Hello, '+data.household.username+'.';$('#account-intro').textContent='You are signed in to your household.';$('#account-actions').hidden=false;return;}
    $('#account-login').hidden=false;$('#forgot').hidden=false;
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
const recovery=$('#recovery');
function showRecovery(active){
  $('#account-login').hidden=active;
  $('#forgot').hidden=active;
  recovery.hidden=!active;
  $('#account-title').textContent=active?'Reset your password':'Welcome back.';
  $('#account-intro').textContent=active?'Ask your local administrator for a one-time reset code. It expires in 15 minutes.':'Sign in with your household account.';
  status('');
}
$('#forgot').addEventListener('click',()=>{
  showRecovery(true);
  recovery.elements.username.value=$('#account-login').elements.username.value;
  $('#account-login').reset();
  recovery.elements.username.focus();
});
$('#cancel-reset').addEventListener('click',()=>location.replace('/account'));
recovery.addEventListener('submit',async event=>{
  event.preventDefault();
  const fields=recovery.elements, send=recovery.querySelector('[type=submit]');
  if(send.disabled)return;
  if(fields.password.value!==fields.confirm.value){status('The passwords do not match.');fields.confirm.focus();return;}
  send.disabled=true;
  const username=fields.username.value;
  try{
    await call('/reset-password','POST',{username,code:fields.code.value,password:fields.password.value});
    recovery.reset();
    history.replaceState(null,'','/account');
    showRecovery(false);
    $('#account-login').elements.username.value=username;
    $('#account-login').elements.password.focus();
    status('Password updated. Sign in with your new password.');
  }catch(error){status(error.message);}
  finally{send.disabled=false;}
});
$('#export-data').onclick=async()=>{
  try{
    const response=await boundFetch('/api/household/data');
    if(!response.ok)throw Error('Could not download your household data.');
    const url=URL.createObjectURL(await response.blob());
    const a=document.createElement('a');a.href=url;a.download='unordinary-household.json';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  }catch(error){status(error.message);}
};
$('#delete-data').onclick=async()=>{
  const value=$('#delete-name').value;
  try{await call('/data','DELETE',managed?{confirmation:value}:{username:value});location.replace('/account');}
  catch(error){status(error.message);}
};
initialize();
