'use client';

import { useEffect, useRef } from 'react';

/**
 * A silent loop over a card's picture, playing while the card is hovered or focused: on the explore cards the
 * render comes to life (cars, people, birds), on the apartment-type cards the furnished plan gives way to life
 * in the apartment. The card is the nearest element marked data-clip-host; it gets data-playing while the clip
 * plays, which is what shows the clip (globals.css).
 *
 * An explore clip starts and ends on the card's own still, so it fades in without a jump. A clip over a
 * different picture passes its own first frame as the poster, shown at once while the video loads.
 * Phones have no hover, so there it plays while the card is mostly on screen. Nothing is downloaded until it is
 * first wanted (preload="none"), and with reduced motion the card stays a still.
 */
export function HoverClip({ src, poster }: { src: string; poster?: string }) {
  const ref = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const video = ref.current;
    const card = video?.closest<HTMLElement>('[data-clip-host]');
    if (!video || !card || matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    const play = () => {
      card.dataset.playing = '';
      // a play() cut short by pause() rejects; that is expected, not an error
      video.play().catch(() => {});
    };
    const stop = () => {
      delete card.dataset.playing;
      video.pause();
    };

    if (matchMedia('(hover: none)').matches) {
      const io = new IntersectionObserver(([e]) => (e.isIntersecting ? play() : stop()), { threshold: 0.6 });
      io.observe(card);
      return () => io.disconnect();
    }

    // focusin/focusout, not focus/blur: they bubble, so a card that is not itself a link (an apartment type,
    // with its button inside) still hears its button being focused
    const events = [
      ['pointerenter', play],
      ['pointerleave', stop],
      ['focusin', play],
      ['focusout', stop],
    ] as const;
    for (const [name, fn] of events) card.addEventListener(name, fn);
    return () => {
      for (const [name, fn] of events) card.removeEventListener(name, fn);
    };
  }, []);

  return <video ref={ref} className="hover-clip" src={src} poster={poster} muted loop playsInline preload="none" aria-hidden="true" />;
}
