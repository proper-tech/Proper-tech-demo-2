'use client';

import React, { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import dynamic from 'next/dynamic';
import { useRouter } from 'next/navigation';
import { floors, towers } from '@/data/building';
import { ROOF_FLOOR } from '@/data/roof';
import type { BlockId } from '@/data/types';
import { fmt } from '@/i18n/config';
import { useI18n } from '@/i18n/I18nProvider';
import type { FloorKey } from './three/BuildingScene';
import type { Tour } from './three/spots';
import { TourBar } from './TourBar';
import { SunPanel } from './SunPanel';
import { DEFAULT_SUN, type SunSettings } from './three/sunSettings';
import { preloadFloor3D } from './three/preload';
import { floorStageRect, liftsOut } from '@/lib/arrive';

const BuildingScene = dynamic(() => import('./three/BuildingScene'), {
  ssr: false,
  loading: () => <div className="stage-loading" />,
});

/** The 3D view's slide to the floor page's place during a lift-out: done well within it (LIFT_TIME, 1.6 s). */
const SLIDE = ['top', 'left', 'width', 'height'].map((p) => `${p} 0.9s cubic-bezier(0.22, 1, 0.36, 1)`).join(', ');

export function FloorPicker({ children }: { children: ReactNode }) {
  const { locale, t } = useI18n();
  const router = useRouter();
  const layer = useRef<HTMLDivElement>(null);
  const [tower, setTower] = useState<BlockId>('B');
  const [hovered, setHovered] = useState<FloorKey | null>(null);
  const [touched, setTouched] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(true);
  const [tour, setTour] = useState<Tour>({ kind: 'overview' });
  // a picked floor: the 3D view zooms in to it, then the floor page opens
  const [zoom, setZoom] = useState<{ key: FloorKey; href: string } | null>(null);
  // a tower floor lifts out of its tower (BuildingScene's LiftOut): meanwhile the 3D view slides from
  // its place here to where the floor page's 3D view will be, so that page can take over from its last
  // frame; the rest of the page fades to the background behind it
  const lifting = zoom !== null && liftsOut(zoom.key.tower, zoom.key.floor);
  const [slide, setSlide] = useState<React.CSSProperties | null>(null);
  const open = (key: FloorKey, href: string) => {
    // the floor's 3D view downloads during the zoom animation
    preloadFloor3D(key.tower);
    if (zoom) return;
    if (reducedMotion || !ready || tour.kind !== 'overview') {
      router.push(href);
      return;
    }
    router.prefetch(href);
    setHovered(key);
    setZoom({ key, href });
    if (liftsOut(key.tower, key.floor) && stage.current) {
      // pinned where it is now, then (next frame) eased to the floor page's place; the canvas follows
      const r = stage.current.getBoundingClientRect();
      const at = (b: { top: number; left: number; width: number; height: number }): React.CSSProperties => ({
        position: 'fixed',
        top: b.top,
        left: b.left,
        width: b.width,
        height: b.height,
        zIndex: 26,
      });
      setSlide(at(r));
      requestAnimationFrame(() => requestAnimationFrame(() => setSlide({ ...at(floorStageRect()), transition: SLIDE })));
    }
  };
  const [sun, setSun] = useState<SunSettings>(DEFAULT_SUN);
  // the 3D view stays under a loader until its models are in and drawn (see BuildingScene)
  const [ready, setReady] = useState(false);
  // The 3D view (three.js and about 10 MB of models) starts loading only when the picker comes
  // within a screen of the viewport, so the rest of the page doesn't wait for it.
  const stage = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  useEffect(() => {
    const el = stage.current;
    if (!el || near) return;
    if (!('IntersectionObserver' in window)) return setNear(true);
    const io = new IntersectionObserver((entries) => entries.some((e) => e.isIntersecting) && setNear(true), { rootMargin: '100% 0px' });
    io.observe(el);
    return () => io.disconnect();
  }, [near]);
  // while the picker is out of sight the 3D view stops drawing, so scrolling the page stays smooth
  const [onScreen, setOnScreen] = useState(true);
  useEffect(() => {
    const el = stage.current;
    if (!el || !('IntersectionObserver' in window)) return;
    const io = new IntersectionObserver((entries) => setOnScreen(entries[entries.length - 1].isIntersecting));
    io.observe(el);
    return () => io.disconnect();
  }, []);
  const [progress, setProgress] = useState(0);
  // full screen for the 3D view: the browser's own where it has one, else the stage fills the window
  const [full, setFull] = useState(false);
  useEffect(() => {
    const sync = () => setFull(document.fullscreenElement === stage.current);
    document.addEventListener('fullscreenchange', sync);
    return () => document.removeEventListener('fullscreenchange', sync);
  }, []);
  useEffect(() => {
    if (!full || document.fullscreenElement) return;
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setFull(false);
    window.addEventListener('keydown', esc);
    document.documentElement.classList.add('has-full-stage');
    return () => {
      window.removeEventListener('keydown', esc);
      document.documentElement.classList.remove('has-full-stage');
    };
  }, [full]);
  const toggleFull = () => {
    const el = stage.current;
    if (!el) return;
    if (document.fullscreenElement) void document.exitFullscreen();
    else if (!full && el.requestFullscreen) el.requestFullscreen().catch(() => setFull(true));
    else setFull(!full);
  };
  const onReady = useCallback(() => setReady(true), []);

  useEffect(() => {
    setReducedMotion(window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }, []);

  // the floor pointed at in the 3D view, for its tag there
  const current = hovered && floors.find((f) => f.tower === hovered.tower && f.floor === hovered.floor);

  return (
    <div className="picker" id="floors">
      {/* the section's heading and lead stay for screen readers and search; on screen the 3D view is the
          whole picker, at the owner's request: floors are picked by pointing at them in it */}
      <div className="visually-hidden">{children}</div>

      {lifting && <div className="lift-backdrop" />}
      <div
        ref={stage}
        className={`tower${zoom ? ' is-zooming' : ''}${lifting ? ' is-lifting' : ''}${full ? ' is-full' : ''}`}
        style={slide ?? undefined}
        onPointerDown={() => setTouched(true)}
      >
        {near && (
          <BuildingScene
            floors={floors}
            hovered={hovered}
            onHover={(key) => {
              // pointing at a floor starts fetching its 3D view
              if (key) preloadFloor3D(key.tower);
              setHovered(key);
              if (key) setTower(key.tower);
            }}
            onOpen={(key) =>
              open(key, `/${locale}/floors/${key.tower}/${key.tower === 'A' || key.tower === 'D' ? (key.floor === 0 ? 'B1' : key.floor) : `${key.floor}`}`)
            }
            autoRotate={ready && !touched && !reducedMotion && hovered === null && !zoom}
            zoomTo={zoom?.key ?? null}
            onZoomed={() => zoom && router.push(zoom.href)}
            layer={layer}
            tour={tour}
            sun={sun}
            onReady={onReady}
            onProgress={setProgress}
            active={onScreen}
          />
        )}
        <div className={`label-layer${tour.kind === 'spot' ? ' is-hidden' : ''}`} ref={layer}>
          {(['A', ...towers, 'D'] as BlockId[]).map((id) => (
            <div key={id} className={`tower-tag${tower === id ? ' is-selected' : ''}`} data-anchor={`tower:${id}`}>
              {fmt(t.home.towerN, { t: id })}
            </div>
          ))}
          {/* the pointed floor, pinned to it in the 3D view */}
          {hovered && hovered.floor > 0 && !zoom && (
            <div className={`floor-hover-tag${current ? ' is-open' : ''}`} data-anchor="hover">
              <strong>
                {hovered.tower === 'A' || hovered.tower === 'D'
                  ? `${fmt(t.home.towerN, { t: hovered.tower })} · ${fmt(t.home.floorN, { n: hovered.floor })}`
                  : hovered.floor === ROOF_FLOOR
                    ? fmt(t.home.towerN, { t: hovered.tower })
                    : fmt(t.home.floorN, { n: hovered.floor })}
              </strong>
              {current && <span>{fmt(t.home.aptN, { n: current.units.length })}</span>}
            </div>
          )}
        </div>
        <TourBar tour={tour} setTour={setTour} />
        <SunPanel setSun={setSun} />
        <button type="button" className="stage-full" onClick={toggleFull} aria-pressed={full} aria-label={full ? t.home.exitFullscreen : t.home.fullscreen} title={full ? t.home.exitFullscreen : t.home.fullscreen}>
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            {full ? <path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" /> : <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />}
          </svg>
        </button>
        <div className={`stage-loader${ready ? ' is-done' : ''}`} role="status" aria-live="polite" aria-hidden={ready}>
          <div className="stage-loader-box">
            <span className="stage-loader-spinner" aria-hidden="true" />
            <p>{t.home.loading3d}</p>
            <div className="stage-loader-bar" aria-hidden="true">
              <span style={{ width: `${ready ? 100 : Math.min(96, Math.round(progress * 0.9 + 4))}%` }} />
            </div>
          </div>
        </div>
        {/* the city round the complex is OpenStreetMap data (city.glb): the ODbL licence needs this credit */}
        <p className="stage-hint">
          {tour.kind === 'spot' ? t.tour.lookHint : t.home.towerHint}
          <br />© OpenStreetMap contributors
        </p>
      </div>
    </div>
  );
}
