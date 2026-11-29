'use client';

import { useEffect, useRef, useState } from 'react';
import { fmt } from '@/i18n/config';
import { useI18n } from '@/i18n/I18nProvider';
import { filmDistances, type LandmarkId } from '@/data/landmarks';

/** The location film, first thing under the hero story: Ulaanbaatar down onto the site, the towers rising out
 *  of the plot, the two main roads, then a route to each landmark (how it is made: location-film/README.md).
 *  It is the page's hook, so it plays by itself, muted and looping, as soon as half of it is on screen, and
 *  stops when it leaves; nothing of it downloads before the visitor scrolls near it.
 *
 *  There are two cuts. Phones (up to 52rem wide) get the upright one, 1080 x 1920, filling their width, with the
 *  words under it. Bigger screens get the wide one, made for them, across the top of the section with the words
 *  under it: 2560 x 1440 where it will be seen sharp (a high-density screen, or one over 1700 px wide), 1920 x 1080
 *  elsewhere. "Watch full screen" switches to a copy of the same cut at about twice the bitrate, from the start:
 *  the satellite pictures are all fine detail. With reduced motion it waits on its poster for a tap.
 *  Browsers keep /media for a week, so a new cut goes in under a new name. */
const PHONE = '(max-width: 52rem)';
const SHARP = '(min-width: 52.01rem) and (min-resolution: 1.5dppx), (min-width: 1700px)';
const UPRIGHT = { film: '/media/location-hook-2.mp4', hq: '/media/location-hook-2-hq.mp4', poster: '/media/location-hook-2-poster.jpg' };
const WIDE = {
  film: '/media/location-hook-3-1080.mp4',
  sharp: '/media/location-hook-3-1440.mp4',
  hq: '/media/location-hook-3-1440-hq.mp4',
  poster: '/media/location-hook-3-poster.jpg',
};
const ORDER: LandmarkId[] = ['roundabout', 'square', 'embassy'];

export function HookFilm() {
  const { t } = useI18n();
  const ref = useRef<HTMLVideoElement>(null);
  const [still, setStill] = useState(false);
  // the poster has to match the cut; the server can't know the screen, so the wide one first, swapped on a phone
  const [poster, setPoster] = useState(WIDE.poster);

  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    if (matchMedia(PHONE).matches) setPoster(UPRIGHT.poster);
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setStill(true);
      return;
    }
    // start fetching a screen before it arrives, so it is ready to play when it does
    const near = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          v.preload = 'auto';
          near.disconnect();
        }
      },
      { rootMargin: '100% 0px' },
    );
    const seen = new IntersectionObserver(
      ([e]) => {
        if (e.intersectionRatio >= 0.5) v.play().catch(() => setStill(true));
        else v.pause();
      },
      { threshold: [0, 0.5] },
    );
    near.observe(v);
    seen.observe(v);
    return () => {
      near.disconnect();
      seen.disconnect();
    };
  }, []);

  // the controls show while the film is full screen, and go again when it comes back to the page
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    const left = () => {
      if (!document.fullscreenElement) v.controls = still;
    };
    document.addEventListener('fullscreenchange', left);
    v.addEventListener('webkitendfullscreen', left);
    return () => {
      document.removeEventListener('fullscreenchange', left);
      v.removeEventListener('webkitendfullscreen', left);
    };
  }, [still]);

  const full = () => {
    const v = ref.current;
    if (!v) return;
    // full screen first, while the tap still counts as the visitor's gesture; then the sharper copy, from the start
    const w = v as HTMLVideoElement & { webkitEnterFullscreen?: () => void };
    if (v.requestFullscreen) v.requestFullscreen().catch(() => w.webkitEnterFullscreen?.());
    else w.webkitEnterFullscreen?.();
    v.controls = true;
    const hq = v.currentSrc.includes('location-hook-2') ? UPRIGHT.hq : WIDE.hq;
    if (!v.currentSrc.endsWith(hq)) {
      v.src = hq;
      v.load();
    } else {
      v.currentTime = 0;
    }
    v.muted = true;
    v.play().catch(() => {});
  };

  return (
    <section className="hook" id="film">
      <div className="hook-frame">
        <video ref={ref} muted loop playsInline preload="none" poster={poster} controls={still} aria-label={t.hook.label}>
          <source media={PHONE} src={UPRIGHT.film} type="video/mp4" />
          <source media={SHARP} src={WIDE.sharp} type="video/mp4" />
          <source src={WIDE.film} type="video/mp4" />
        </video>
      </div>
      <div className="hook-text fx">
        <div className="hook-intro">
          <p className="hook-eyebrow">{t.hook.eyebrow}</p>
          <h2>{t.hook.heading}</h2>
          <p className="lead">{t.hook.lead}</p>
        </div>
        <div className="hook-detail">
          <ol className="hook-places">
            {ORDER.map((id) => (
              <li key={id}>
                <span>{t.location[id]}</span>
                <strong>{fmt(t.hook.km, { km: filmDistances[id].toFixed(1) })}</strong>
              </li>
            ))}
          </ol>
          <div className="hook-actions">
            <button type="button" className="pill pill-primary" onClick={full}>
              {t.hook.watch}
            </button>
            <a className="pill pill-quiet" href="#floors">
              {t.story.towers.link}
            </a>
          </div>
          <p className="note">{t.hook.note}</p>
        </div>
      </div>
    </section>
  );
}
