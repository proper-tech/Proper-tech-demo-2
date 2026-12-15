'use client';

import { useRef } from 'react';

/** "Watch the introduction" on the home page's hero: the button opens the introduction film on its own, full
 *  screen over the page, with sound and the player's own controls; the cross, Esc or a click beside the film
 *  closes it and stops it. The film is not fetched until the button is pressed (preload="none"). */
export function FilmDialog({ src, poster, watch, close }: { src: string; poster: string; watch: string; close: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const film = useRef<HTMLVideoElement>(null);

  const open = () => {
    dialog.current?.showModal();
    film.current?.play().catch(() => {
      // the browser wants a press on the player itself: its controls are there for that
    });
  };
  const shut = () => dialog.current?.close();

  return (
    <>
      <button type="button" className="story-watch" onClick={open}>
        <span className="story-watch-icon" aria-hidden="true" />
        {watch}
      </button>
      <dialog
        ref={dialog}
        className="film-dialog"
        aria-label={watch}
        onClose={() => film.current?.pause()}
        onClick={(e) => {
          // a click on the dark around the film closes it; one on the film is the player's own
          if (e.target === e.currentTarget) shut();
        }}
      >
        <video ref={film} controls playsInline preload="none" poster={poster} src={src} />
        <button type="button" className="film-dialog-close" aria-label={close} onClick={shut}>
          <span aria-hidden="true">×</span>
        </button>
      </dialog>
    </>
  );
}
