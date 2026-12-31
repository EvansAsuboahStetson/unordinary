export async function identityConfig() {
  const response = await fetch('/api/identity/config', {credentials: 'same-origin', cache: 'no-store'});
  if (response.ok) {
    const config = await response.json();
    if (config.provider === 'local' || config.provider === 'descope') return config;
  }
  throw Error('Sign-in settings are unavailable. Reload to try again.');
}
