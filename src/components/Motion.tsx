'use client';

import { useEffect, useLayoutEffect } from 'react';

// The home page's motion layer:
//   - the header floats over the film and turns solid once the film has scrolled past;
//   - the hero film starts once the page has loaded, with a button to pause it;
//   - everything marked .fx fades up out of a slight blur as it comes into view, siblings one after
//     another, and numbers marked data-count count up to their value.
// Nothing moves for visitors who ask for reduced motion: the pre-paint script in the layout only adds
// html.js-motion when motion is fine, every hidden-until-revealed style hangs off that class, and the film
// is paused. Mount it last on the page so its effect runs after hydration.

export function Motion() {
  // Switching language is a client-side navigation that mounts the language's layout afresh, and React then
  // strips every attribute from <html> before setting its own (it keeps the element: acquireSingletonInstance),
  // html.js-motion among them. The layout's pre-paint script doesn't run again, so without this the film
  // never started after a language switch. The class goes back by the same rule,
  // before the new page is painted, so the reveals don't flash.
  useLayoutEffect(() => {
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) document.documentElement.classList.add('js-motion');
  }, []);

  useEffect(() => {
    const html = document.documentElement;
    if (!html.classList.contains('js-motion')) {
      document.querySelectorAll<HTMLVideoElement>('video[autoplay]').forEach((v) => v.pause());
      return;
    }
    html.classList.add('motion-ok'); // tells the layout's failsafe that the reveals are running
    const off: (() => void)[] = [];

    // header: solid once the film is behind it
    const story = document.querySelector<HTMLElement>('.story');
    const onScroll = () => html.toggleAttribute('data-scrolled', story ? story.getBoundingClientRect().bottom < 72 : scrollY > 40);
    onScroll();
    addEventListener('scroll', onScroll, { passive: true });
    off.push(() => {
      removeEventListener('scroll', onScroll);
      html.removeAttribute('data-scrolled');
    });

    // The hero film doesn't come with the page (page.tsx): once the page has loaded it starts over its still,
    // which fades out when it plays. On a slow or data-saving connection the still stays. The button pauses and
    // plays it, and it rests while scrolled out of sight.
    const film = document.querySelector<HTMLVideoElement>('.story-film');
    const toggle = document.querySelector<HTMLButtonElement>('.story-toggle');
    if (story && film) {
      const conn = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
      // Only the visitor's own data-saving setting keeps the still. Chrome's effectiveType is a rough guess that swings
      // from "4g" to "3g" or even "slow-2g" on the same fast connection (seen on localhost), and skipping on it left
      // the film unplayed for visitors with a perfectly good one; on a really slow link the still simply stays longer.
      const thrifty = conn?.saveData === true;
      let paused = false; // by the visitor
      let seen = true;
      const run = () => {
        if (!paused && seen && film.preload === 'auto')
          film.play().catch((e: DOMException) => {
            // The browser refused to start it by itself (Safari in Low Power Mode, a strict autoplay setting): the
            // still stays, and the button offers play, which a click is allowed to do. A play() cut short by
            // pause() also rejects; that one is expected, not an error.
            if (e.name !== 'NotAllowedError') return;
            paused = true;
            label();
          });
        else film.pause();
      };
      const label = () => {
        if (!toggle) return;
        toggle.setAttribute('aria-label', (paused ? toggle.dataset.play : toggle.dataset.pause) ?? '');
        toggle.dataset.state = paused ? 'paused' : 'playing';
      };
      const onToggle = () => {
        paused = !paused;
        label();
        run();
      };
      const playing = () => story.querySelector('.story-stage')?.classList.add('is-playing');
      // While the film is over its map (data-map on the video, page.tsx) the name and its lines step aside, and they
      // come back in turn as the towers rise out of the map. Paused, they always show.
      const [mapIn, mapOut] = (film.dataset.map ?? '').split(' ').map(Number);
      const onTime = () => {
        const t = film.currentTime;
        story.toggleAttribute('data-map', !film.paused && t >= mapIn && t < mapOut);
      };
      const onLoad = () => {
        if (thrifty) return;
        film.preload = 'auto';
        film.load();
        if (toggle) toggle.hidden = false;
        label();
        run();
      };
      const io = new IntersectionObserver(([e]) => {
        seen = e.isIntersecting;
        run();
      });
      io.observe(story);
      // A phone held upright gets the film's portrait cut (<source media>), picked only when the video loads, so
      // turning the phone loads it again to pick the other cut.
      const cut = film.querySelector<HTMLSourceElement>('source[media]')?.media;
      const turned = cut ? matchMedia(cut) : null;
      const swap = () => {
        if (film.preload !== 'auto') return;
        film.load();
        run();
      };
      film.addEventListener('playing', playing, { once: true });
      if (mapIn < mapOut) {
        film.addEventListener('timeupdate', onTime);
        film.addEventListener('pause', onTime);
      }
      toggle?.addEventListener('click', onToggle);
      turned?.addEventListener('change', swap);
      if (document.readyState === 'complete') onLoad();
      else addEventListener('load', onLoad, { once: true });
      off.push(() => {
        io.disconnect();
        film.removeEventListener('playing', playing);
        film.removeEventListener('timeupdate', onTime);
        film.removeEventListener('pause', onTime);
        story.removeAttribute('data-map');
        toggle?.removeEventListener('click', onToggle);
        turned?.removeEventListener('change', swap);
        removeEventListener('load', onLoad);
        film.pause();
      });
    }

    // reveals: only what is still below the fold waits for its turn (no flicker on a mid-page reload)
    const count = (el: HTMLElement) => {
      const to = Number(el.dataset.count);
      const t0 = performance.now();
      const step = (t: number) => {
        const k = Math.min(1, (t - t0) / 1200);
        el.textContent = Math.round(to * (1 - (1 - k) ** 3)).toLocaleString('en-US');
        if (k < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    };
    const io = new IntersectionObserver(
      (es) =>
        es.forEach((e) => {
          if (!e.isIntersecting) return;
          e.target.classList.add('is-in');
          e.target.querySelectorAll<HTMLElement>('[data-count]').forEach(count);
          io.unobserve(e.target);
        }),
      // starts as a section begins to slide in, so it has finished by the time the page lands on it
      { rootMargin: '0px 0px 15% 0px' },
    );
    document.querySelectorAll<HTMLElement>('.fx').forEach((el) => {
      if (el.getBoundingClientRect().top < innerHeight * 0.9) return;
      el.classList.add('rv');
      el.style.setProperty('--i', String([...el.parentElement!.children].indexOf(el) % 4));
      io.observe(el);
    });
    off.push(() => io.disconnect());

    return () => off.forEach((f) => f());
  }, []);

  return null;
}
