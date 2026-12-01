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
  const intro = slides[0];
  const fire = intro.querySelector('.arena-intro-fire')?.getContext('2d');
  let fireFrame;
  let fireStarted;

  function drawFire(now) {
    if (document.hidden || !intro.classList.contains('is-intro-playing')) return;
    const t = (now - fireStarted) / 1000;
    fire.clearRect(0, 0, 320, 300);
    const heat = fire.createLinearGradient(0, 270, 0, 42);
    heat.addColorStop(0, '#ffc16b');
    heat.addColorStop(.38, '#ff922e');
    heat.addColorStop(.69, '#ff6a1dcc');
    heat.addColorStop(1, '#ff6a1d00');
    fire.fillStyle = heat;
    fire.globalCompositeOperation = 'lighter';
    for (let plume = 0; plume < 16; plume++) {
      const phase = plume * 2.399;
      const base = 55 + plume * 14;
      const height = 121 + 87 * (.5 + .5 * Math.sin(t * (2.1 + plume * .07) + phase));
      const points = Array.from({length: 22}, (_, i) => {
        const rise = i / 21;
        const wave = Math.sin(rise * 8 - t * 5 + phase) + .4 * Math.sin(rise * 19 - t * 9 + phase);
        return {x: base + wave * rise * 24, y: 270 - rise * height, width: 17 * (1 - rise) ** 1.25};
      });
      fire.globalAlpha = .30;
      fire.beginPath();
      fire.moveTo(points[0].x - points[0].width, 270);
      for (const point of points) fire.lineTo(point.x - point.width, point.y);
      for (const point of points.reverse()) fire.lineTo(point.x + point.width, point.y);
      fire.closePath();
      fire.fill();
    }
    fireFrame = requestAnimationFrame(drawFire);
  }

  function updateFire() {
    if (!fire) return;
    cancelAnimationFrame(fireFrame);
    fire.clearRect(0, 0, 320, 300);
    if (document.hidden || !intro.classList.contains('is-intro-playing')) return;
    fireStarted = performance.now();
    fireFrame = requestAnimationFrame(drawFire);
  }

  function schedule() {
    clearTimeout(timer);
    if (!stopped && !hovered && !document.hidden && !hero.matches(':focus-within')) {
      // Dejar visible el logo completo al menos 4 s tras su aparición.
      const introDelay = hero.closest('.arena-holiday') ? 13900 : 10400;
      const delay = intro.classList.contains('is-intro-playing') ? introDelay : 8000;
      timer = setTimeout(() => show(index + 1), delay);
    }
  }

  function show(next, manual = false) {
    index = (next + slides.length) % slides.length;
    slides.forEach((slide, i) => { slide.hidden = i !== index; });
    intro.classList.toggle('is-intro-playing', index === 0 && !stopped && !reducedMotion.matches);
    updateFire();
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
    if (stopped || reducedMotion.matches) intro.classList.remove('is-intro-playing');
    updateFire();
    schedule();
  }

  hero.querySelector('[data-arena-prev]').onclick = () => show(index - 1, true);
  hero.querySelector('[data-arena-next]').onclick = () => show(index + 1, true);
  pause.onclick = () => { stopped = !stopped; updatePause(); };
  hero.addEventListener('mouseenter', () => { hovered = true; schedule(); });
  hero.addEventListener('mouseleave', () => { hovered = false; schedule(); });
  hero.addEventListener('focusin', schedule);
  hero.addEventListener('focusout', () => setTimeout(schedule, 0));
  document.addEventListener('visibilitychange', () => { schedule(); updateFire(); });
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
