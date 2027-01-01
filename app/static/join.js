const form = document.querySelector('form');
const statusText = document.querySelector('#status');
form.addEventListener('submit', async event => {
  event.preventDefault();
  const button = form.querySelector('button');
  button.disabled = true;
  try {
    const response = await fetch('/api/pilot-interest', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({email: form.email.value.trim(), adult: document.querySelector('#adult').checked})
    });
    if (!response.ok) throw Error(response.status === 422 ? 'Check your email address and adult confirmation.' : 'Your request could not be saved. Please try again later.');
    form.reset();
    statusText.textContent = 'Thanks! Your request was saved. We’ll email you if a spot opens.';
  } catch (error) {
    statusText.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
