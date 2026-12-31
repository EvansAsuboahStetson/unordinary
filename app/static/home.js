const deck = document.querySelector('.picks');
const cards = [...deck.querySelectorAll('.pick')];
const surprise = document.querySelector('#surprise');
const prompts = ['What changes if everyone plays with one hand?', 'What new role could someone invent?', 'How could everyone win together?', 'What happens if you swap who makes the rules?'];
function addRemix(card, index) {
  const button = document.createElement('button');
  button.textContent = 'Make it yours';
  const prompt = document.createElement('p');
  prompt.setAttribute('aria-live', 'polite');
  button.onclick = () => {
    prompt.textContent = prompts[index++ % prompts.length];
    button.textContent = 'Try another twist';
  };
  card.lastElementChild.append(button, prompt);
}
cards.forEach(addRemix);
surprise.hidden = false;
surprise.onclick = () => {
  const choices = cards.filter(card => !card.open);
  const chosen = choices[Math.floor(Math.random() * choices.length)];
  chosen.open = true;
  chosen.querySelector('summary').focus();
};

async function rotate() {
  const response = await fetch('/static/play-cards.json');
  if (!response.ok) return;
  const catalogue = await response.json();
  const filters = [a => a.minutes <= 10, a => a.setting !== 'outdoors', a => a.setting !== 'indoors', a => !a.materials.length];
  let turn = Math.floor(Date.now() / 86400000);
  function deal() {
    const used = new Set();
    cards.forEach((card, index) => {
      const pool = catalogue.filter(a => filters[index](a) && !used.has(a.id));
      const a = pool[turn % pool.length];
      used.add(a.id);
      card.open = false;
      card.querySelector('img').src = '/static/art/' + a.id + '.svg';
      card.querySelector('strong').textContent = a.title;
      const body = card.lastElementChild;
      body.replaceChildren();
      const info = document.createElement('p');
      info.textContent = a.minutes + ' minutes · ' + (a.materials.join(', ') || 'No materials');
      const steps = document.createElement('ol');
      for (const step of a.steps) {
        const li = document.createElement('li');
        li.textContent = step;
        steps.append(li);
      }
      const safety = document.createElement('p');
      safety.textContent = a.safety;
      body.append(info, steps, safety);
      addRemix(card, turn + index);
    });
    turn++;
  }
  if (!cards.some(card => card.open)) deal();
  const shuffle = document.createElement('button');
  shuffle.textContent = 'Shuffle the cards';
  shuffle.className = 'shuffle';
  shuffle.onclick = deal;
  surprise.after(shuffle);
}
rotate().catch(() => {});

const viewer = document.querySelector('#screen-preview');
for (const trigger of document.querySelectorAll('.preview-open')) {
  trigger.addEventListener('click', () => {
    const title = trigger.closest('article').querySelector('h3').textContent;
    viewer.querySelector('h2').textContent = title;
    const image = viewer.querySelector('img');
    image.src = trigger.querySelector('img').src;
    image.alt = title + ' — product screenshot';
    viewer.showModal();
    viewer.scrollTop = 0;
  });
}

if (location.hash === '#play') {
  let interrupted = false;
  const cancel = () => { interrupted = true; };
  for (const event of ['pointerdown', 'wheel', 'keydown']) {
    window.addEventListener(event, cancel, {once: true, passive: true});
  }
  window.addEventListener('load', async () => {
    await document.fonts.ready;
    if (!interrupted && location.hash === '#play') document.querySelector('#play').scrollIntoView();
  }, {once: true});
}
