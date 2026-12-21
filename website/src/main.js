// Page behaviour. Everything here is an enhancement: the built HTML already
// holds every word, so the page reads correctly before this file loads.
const root = document.documentElement;
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
root.classList.add('js');

// Route explorer: show the matching explanation and light the path in 3D.
const explorer = document.querySelector('.explorer');
let sceneApi = null;
let touched = false;

function currentRoute() {
  const assistant = explorer.querySelector('input[name="assistant"]:checked');
  const source = explorer.querySelector('input[name="source"]:checked').value;
  let match = null;
  for (const result of explorer.querySelectorAll('.route-result')) {
    const fits = result.dataset.source === source
      && (!result.dataset.family || result.dataset.family === assistant.dataset.family);
    result.hidden = !fits;
    if (fits) match = result;
  }
  return { assistant: assistant.value, provider: match.dataset.provider };
}

function showRoute() {
  const route = currentRoute();
  // Until someone makes a choice, the diagram shows every path at once.
  if (touched) sceneApi?.setRoute(route.assistant, route.provider);
}
explorer.addEventListener('change', () => { touched = true; showRoute(); });
showRoute();

// The 3D diagram loads after the text, and only where WebGL is available.
const figure = document.getElementById('scene');
import('./scene/scene.js').then(({ createScene }) => {
  sceneApi = createScene(figure, { reducedMotion });
  figure.classList.add('is-3d');
  showRoute();
  const routerSection = document.getElementById('router');
  const onScroll = () => {
    const top = routerSection.getBoundingClientRect().top;
    sceneApi.setProgress(Math.min(1, Math.max(0, 1 - top / window.innerHeight)));
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
}).catch(() => { /* No WebGL: the labelled diagram stays as a flat layout. */ });

// Install prompts: show one at a time and copy it to the clipboard.
const prompts = document.querySelectorAll('.prompt');
function showPrompt(id) {
  for (const prompt of prompts) prompt.hidden = prompt.dataset.prompt !== id;
}
document.querySelector('.prompts .segmented').addEventListener('change', (event) => showPrompt(event.target.value));
showPrompt(document.querySelector('input[name="prompt"]:checked').value);
for (const prompt of prompts) {
  const button = prompt.querySelector('.copy');
  const text = prompt.querySelector('pre');
  const status = prompt.querySelector('.copy-status');
  const label = button.textContent;
  button.hidden = false;
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(text.textContent);
      button.textContent = button.dataset.copied;
      status.textContent = '';
      setTimeout(() => { button.textContent = label; }, 2000);
    } catch {
      // Clipboard access was refused: select the prompt so Ctrl or Cmd + C works.
      window.getSelection().selectAllChildren(text);
      status.textContent = button.dataset.failed;
    }
  });
}

// Legacy or greenfield: reorder the three stages and swap the summary.
const stages = document.querySelector('.stages');
document.querySelector('#codebase .segmented').addEventListener('change', (event) => {
  const mode = event.target;
  for (const summary of document.querySelectorAll('.mode-summary')) {
    summary.hidden = summary.dataset.mode !== mode.value;
  }
  for (const id of mode.dataset.order.split(',')) {
    stages.append(stages.querySelector(`[data-stage="${id}"]`));
  }
});

// Skill filter chips.
const chips = document.querySelectorAll('.chip');
for (const chip of chips) {
  chip.addEventListener('click', () => {
    for (const other of chips) other.setAttribute('aria-pressed', String(other === chip));
    for (const skill of document.querySelectorAll('.skill')) {
      skill.hidden = chip.dataset.filter !== 'all' && skill.dataset.domain !== chip.dataset.filter;
    }
  });
}

// Sample spend bar: segment widths come from the sample shares.
for (const segment of document.querySelectorAll('.spend-bar [data-share]')) {
  segment.style.flexGrow = segment.dataset.share;
}

// Reveal sections as they scroll in.
const reveals = document.querySelectorAll('.reveal');
if (reducedMotion) {
  for (const element of reveals) element.classList.add('in');
} else {
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add('in');
      observer.unobserve(entry.target);
    }
  }, { rootMargin: '0px 0px -8% 0px' });
  for (const element of reveals) observer.observe(element);
}

// Cards lean slightly towards the pointer. Mouse only, and never with reduced motion.
if (!reducedMotion && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
  for (const card of document.querySelectorAll('.tilt, .mock-tilt')) {
    card.addEventListener('pointermove', (event) => {
      const box = card.getBoundingClientRect();
      card.style.setProperty('--tilt-x', ((event.clientX - box.left) / box.width - 0.5).toFixed(3));
      card.style.setProperty('--tilt-y', ((event.clientY - box.top) / box.height - 0.5).toFixed(3));
    });
    card.addEventListener('pointerleave', () => {
      card.style.removeProperty('--tilt-x');
      card.style.removeProperty('--tilt-y');
    });
  }
}

const header = document.querySelector('.site-header');
const onHeaderScroll = () => header.classList.toggle('scrolled', window.scrollY > 24);
window.addEventListener('scroll', onHeaderScroll, { passive: true });
onHeaderScroll();
