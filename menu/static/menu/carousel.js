(() => {
  const hero = document.querySelector('.arena-hero');
  if (!hero) return;
  const slides = [...hero.querySelectorAll('[data-arena-slide]')];
  const controls = hero.querySelector('.arena-controls');
  const position = hero.querySelector('[data-arena-position]');
  const pause = hero.querySelector('[data-arena-pause]');
  const dots = slides.map(() => document.createElement('i'));
  hero.querySelector('[data-arena-dots]').append(...dots);
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let index = 0;
  let stopped = reducedMotion.matches;
  let timer;
  let hovered = false;
  let touchStart;

  function schedule() {
    clearTimeout(timer);
    if (!stopped && !hovered && !document.hidden && !hero.matches(':focus-within')) {
      timer = setTimeout(() => show(index + 1), 8000);
    }
  }

  function show(next, manual = false) {
    index = (next + slides.length) % slides.length;
    slides.forEach((slide, i) => { slide.hidden = i !== index; });
    dots.forEach((dot, i) => dot.classList.toggle('is-current', i === index));
    position.setAttribute('aria-live', manual ? 'polite' : 'off');
    position.textContent = `${index + 1} / ${slides.length}`;
    schedule();
  }

  function updatePause() {
    const label = stopped ? 'Reproducir carrusel' : 'Pausar carrusel';
    pause.setAttribute('aria-label', label);
    pause.title = label;
    pause.classList.toggle('is-paused', stopped);
    schedule();
  }

  hero.querySelector('[data-arena-prev]').onclick = () => show(index - 1, true);
  hero.querySelector('[data-arena-next]').onclick = () => show(index + 1, true);
  pause.onclick = () => { stopped = !stopped; updatePause(); };
  hero.addEventListener('mouseenter', () => { hovered = true; schedule(); });
  hero.addEventListener('mouseleave', () => { hovered = false; schedule(); });
  hero.addEventListener('focusin', schedule);
  hero.addEventListener('focusout', () => setTimeout(schedule, 0));
  document.addEventListener('visibilitychange', schedule);
  reducedMotion.addEventListener('change', () => { stopped = reducedMotion.matches; updatePause(); });
  hero.addEventListener('touchstart', (event) => {
    const touch = event.changedTouches[0];
    touchStart = {x: touch.clientX, y: touch.clientY};
  }, {passive: true});
  hero.addEventListener('touchend', (event) => {
    if (!touchStart) return;
    const touch = event.changedTouches[0];
    const dx = touch.clientX - touchStart.x;
    const dy = touch.clientY - touchStart.y;
    touchStart = null;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.5) {
      show(index + (dx < 0 ? 1 : -1), true);
    }
  }, {passive: true});
  hero.addEventListener('touchcancel', () => { touchStart = null; });
  controls.hidden = false;
  updatePause();
  show(0);
})();
