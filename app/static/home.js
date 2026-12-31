const surprise = document.querySelector('#surprise');
surprise.hidden = false;
surprise.addEventListener('click', () => {
  const choices = [...document.querySelectorAll('.pick:not([open])')];
  const chosen = choices[Math.floor(Math.random() * choices.length)];
  chosen.open = true;
  chosen.querySelector('summary').focus();
  chosen.scrollIntoView({block: 'center'});
});
