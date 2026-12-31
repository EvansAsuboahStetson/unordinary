import {identityConfig} from './identity-config.js';
import {loadComponent} from './identity-sdk.js';

const role = location.pathname === '/identity/admin' ? 'admin' : 'household';
const status = document.querySelector('#identity-status');
const back = document.querySelector('#identity-back');
back.href = role === 'admin' ? '/admin' : '/account';
document.querySelector('h1').textContent = role === 'admin' ? 'Administrator sign-in' : 'Household sign-in';

async function start() {
  const config = await identityConfig();
  if (config.provider !== 'descope') throw Error('Managed sign-in is unavailable.');
  await loadComponent();
  const flow = document.createElement('descope-wc');
  flow.setAttribute('project-id', config.project_id);
  flow.setAttribute('flow-id', role === 'admin' ? config.admin_flow : config.household_flow);
  flow.setAttribute('base-url', 'https://api.descope.com');
  flow.setAttribute('store-last-authenticated-user', 'false');
  flow.addEventListener('error', () => {status.textContent = 'Sign-in could not finish. Return and try again.';});
  flow.addEventListener('success', async event => {
    const token = event.detail?.sessionJwt;
    if (typeof token !== 'string' || !token.length) {
      status.textContent = 'Sign-in could not finish. Return and try again.';
      return;
    }
    status.textContent = 'Checking your pilot access…';
    try {
      const result = await fetch('/api/identity/' + role + '/session', {
        method: 'POST', headers: {Authorization: 'Bearer ' + token},
        credentials: 'same-origin', redirect: 'error', cache: 'no-store'
      });
      if (result.ok) {
        location.replace(role === 'admin' ? '/admin' : '/');
        return;
      }
      status.textContent = result.status === 403
        ? 'Access was declined. Ask your pilot organizer to check your invitation and sign-in requirements.'
        : 'Sign-in could not finish. Return and try again.';
    } catch {
      status.textContent = 'Could not reach Unordinary. Return and try again.';
    }
  }, {once: true});
  status.textContent = '';
  document.querySelector('#identity-form').append(flow);
}
start().catch(error => {status.textContent = error.message;});
