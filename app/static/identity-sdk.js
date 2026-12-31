// Pinned release on Descope's official CDN. Re-verify SRI before upgrading.
export async function loadComponent() {
  const script = document.createElement('script');
  script.src = 'https://descopecdn.com/npm/@descope/web-component@4.14.7/dist/index.js';
  script.integrity = 'sha384-63c229M4/oWTczMNdn4Zn5+MX6yOiWJkcoC78gE2QwbzWWzHKBtUO7Mn5jv+vf9o';
  script.crossOrigin = 'anonymous';
  script.referrerPolicy = 'no-referrer';
  await new Promise((resolve, reject) => {
    script.onload = resolve;
    script.onerror = () => reject(Error('The secure sign-in form could not load.'));
    document.head.append(script);
  });
  const element = customElements.get('descope-wc');
  if (!element) throw Error('The secure sign-in form is unavailable.');
  element.sdkConfigOverrides = {persistTokens: false, autoRefresh: false};
}
