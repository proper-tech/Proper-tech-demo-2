import type React from 'react';
import Link from 'next/link';
import { CallbackForm } from '@/components/CallbackForm';
import { FloorPicker } from '@/components/FloorPicker';
import { HoverClip } from '@/components/HoverClip';
import { Motion } from '@/components/Motion';
import { SitePlan } from '@/components/SitePlan';
import { PlanGroup } from '@/components/Plan2D';
import { FLOOR_MAX, capacity, units } from '@/data/building';
import { apartmentTypes, flatColors, layouts } from '@/data/layouts';
import { planPhotos } from '@/data/planPhotos';
import { fmt, getDict } from '@/i18n/config';
import { SALES_PHONE } from '@/data/contact';
import { layoutArea, m, maxCeiling } from '@/lib/geometry';

// The home page, scrolling freely: a full-screen film of the complex behind the name, then the floor picker,
// four ways to explore as photo cards, the apartment types in a sideways row, the site plan on an amber band and
// a contact close. Motion.tsx (mounted last) starts the film, fades things in and counts the figures.

/** The hero film: 28 s, looping. Four shots of the complex at sunset, cut from Kling 2.5 clips (Magnific) animated
 *  from frames of it (a drone push towards the towers, a rise between them past the glass corners, a slide along an
 *  apartment's oak dining table, the roof garden with people). Then the camera climbs until the city becomes the
 *  location film's map (location-film/), warmed to the sunset light and sped up: Ulaanbaatar's outline and the dive
 *  into the city (2.5-7 s of that film), the main roads drawing in, the routes to Bayanburd roundabout, Sükhbaatar
 *  Square and the Embassy of China (24-37 s, before the closing panel), then the routes draw back along themselves
 *  into the site while the camera settles, in one unbroken shot (21.5-23.4 s; scripts/hero-routes-return.py), and
 *  the map zooms down onto the site (that film's own zoom out from the site, 17.8-24 s, played backwards and eased), and the towers rise
 *  out of its outline back into the opening frame, so the loop has no seam. The moves into the map, across it to the
 *  roads and out of it are Kling clips whose first and last frames are the pieces' own; the zoom onto the site is
 *  the map itself, lined up with the frames either side of it by the roads, and it runs straight into the towers'
 *  move without stopping, so the joins don't show. The whole map stretch (from the climb into it to the towers'
 *  rise) was then sharpened with Magnific's precision video upscale and colour-matched to the rest; the map's lines,
 *  labels and distances keep their shapes. The interior, roof and wide frames were sharpened with Magnific first.
 *  That upscale smeared the satellite picture, though, so cut 10 puts the map film's own frames back wherever the
 *  film shows them unchanged (the city's outline and the dive, the roads and the routes: about 11 of the 17 s):
 *  each frame takes its detail from the location film's 1440p master and its colour, light and vignette from the
 *  graded film, at that frame's own time. It also remakes the rest of the map stretch from those sharp frames:
 *  the climb out of the roof garden into the map is a Seedance 2.5 clip (Higgsfield) and the towers' rise out of
 *  the plot a Kling 2.5 clip (Magnific), each between a frame of the film and a graded frame of the map; the
 *  routes-return shot is made again by the same script from the sharp frames (the routes' last frame and the map
 *  film's roads-only frame); the zoom onto the site is the map film's own zoom out, backwards and eased. The
 *  move across the map to the roads is still the earlier Kling clip. Frame times are cut 9's up to the towers'
 *  rise, so the portrait cut's pan still holds. Cut 11 (scripts/hero-film-11.py) changes five things in cut 10: the
 *  kitchen is golden hour (its frame relit by GPT Image 2.6, then a slow push-in by MAGI-2, both in Higgsfield); the
 *  climb into the map and the zoom onto the site, which were radial blurs, are MAGI-2 shots between the film's own
 *  frames either side; the routes-return shot draws one SEBOTSE label instead of two; and the descent onto the city
 *  gets more contrast and colour. It is 2.2 s longer. Browsers that play AV1 get an AV1 copy at about half the size.
 *  The film is a visualisation, and says so on the page. The still is the sunset render the film opens on, shown at once in the size the screen
 *  needs; the film starts only once the page has loaded (Motion.tsx). Browsers keep /media for a week
 *  (next.config.ts), so a new cut goes in under a new name, never over the old one. */
const HERO = '/media/hero-sunset';
const HERO_FILM = '/media/hero-film-11.mp4';
/** The same film in AV1, about half the bytes; a browser that can't play it takes the H.264 one after it. */
const HERO_FILM_AV1 = '/media/hero-film-11-av1.mp4';
const AV1 = 'video/mp4; codecs="av01.0.08M.08"';
/** Where the film is over its map, in seconds: from just before the climb into it (7.9 s) to the towers standing
 *  whole again (29.3 s in cut 11, which is 2.2 s longer than cut 10 before that point). The name and its lines step
 *  aside meanwhile so the map's own labels and routes read, and come back as the towers rise (Motion.tsx). The
 *  portrait cut has the same timing. A new cut needs these again. */
const HERO_FILM_MAP = '7.4 29.3';
/** The film fills the screen (object-fit: cover), so a phone held upright only ever shows the middle of each
 *  frame. Such screens get that middle as its own file, 720 x 1080 cut from the centre at full height: as sharp,
 *  at about a third of the pixels; over the map's routes it pans from the roundabout's label to the square's and the embassy's, which sit
 *  further apart than that cut is wide. Motion.tsx loads it again if the phone is turned. */
const PORTRAIT = '(max-aspect-ratio: 2/3)';
const portraitCut = (src: string) => src.replace(/\.mp4$/, '-portrait.mp4');
/** The window views' band in "Step inside": the drone's photograph out of the top floor's north-east apartment
 *  (B1606) and the image model's three other seasons of it (public/views/window/NE/floor-16), crossfading. */
const BAND_SEASONS = ['winter', 'spring', 'summer', 'autumn'] as const;
const bandPic = (season: string, w: number) => `/media/renders/window-${season}-${w}.webp`;

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const t = getDict(locale);
  // the three plans are drawn at one scale, so their sizes compare at a glance
  const planW = Math.max(...apartmentTypes.map(({ layout }) => layouts[layout].w));
  const planD = Math.max(...apartmentTypes.map(({ layout }) => layouts[layout].d));
  // ...and so are their furnished top views (sizes in metres, src/data/planPhotos.ts)
  const picW = Math.max(...apartmentTypes.map(({ plans }) => planPhotos[plans[0]]?.w ?? 0));
  const picH = Math.max(...apartmentTypes.map(({ plans }) => planPhotos[plans[0]]?.h ?? 0));
  // an apartment with the rendered 360° photo tour (plan D), for the "walk through" card
  const showUnit = units.find((u) => u.layout === 'D') ?? units[0];

  // places to step into that the page itself doesn't show (the floor picker and site plan are on it)
  const explore = [
    // golden-hour renders (Magnific: upscaled, relit to the hero's light), each with its hover clip of the same name
    { key: 'apartment', img: 'corner-gold', href: `/${locale}/apartments/${showUnit?.id}?view=tour` },
    { key: 'shops', img: 'podium-gold', href: `/${locale}/floors/A/1?view=360` },
    { key: 'podium', img: 'aerial-gold', href: `/${locale}/floors/A/4` },
  ] as const;

  return (
    <main className="home">
      <section className="story">
        {/* the hero: a 30-second film of the complex and its place in the city (page top), playing in a loop behind the
            name. The still shows at once; Motion.tsx starts the film once the page has loaded, and not at all for
            reduced motion or on a slow or data-saving connection. The button pauses it (a loop over 5 s must
            have one). */}
        <div className="story-stage">
          <video className="story-film" muted loop playsInline preload="none" aria-hidden="true" data-map={HERO_FILM_MAP}>
            <source media={PORTRAIT} src={portraitCut(HERO_FILM_AV1)} type={AV1} />
            <source media={PORTRAIT} src={portraitCut(HERO_FILM)} type="video/mp4" />
            <source src={HERO_FILM_AV1} type={AV1} />
            <source src={HERO_FILM} type="video/mp4" />
          </video>
          <picture>
            <source type="image/avif" srcSet={`${HERO}-1200.avif 1200w, ${HERO}-2400.avif 2400w`} sizes="100vw" />
            <img
              className="story-still"
              src={`${HERO}-2400.webp`}
              srcSet={`${HERO}-1200.webp 1200w, ${HERO}-2400.webp 2400w`}
              sizes="100vw"
              alt=""
              fetchPriority="high"
              decoding="async"
            />
          </picture>
        </div>

        <div className="story-intro">
          <p className="story-kicker">{t.home.address}</p>
          <h1>{t.site.name}</h1>
          <p className="story-lead">{t.hero.lead}</p>
          <div className="actions">
            <a className="pill pill-primary" href="#floors">
              {t.hero.toFloors}
            </a>
          </div>
        </div>

        <div className="story-controls">
          <span>{t.hero.visual}</span>
          <button type="button" className="story-toggle" data-pause={t.hero.pause} data-play={t.hero.play} aria-label={t.hero.pause} hidden>
            <span aria-hidden="true" />
          </button>
        </div>
      </section>

      {/* a pause between the film and the 3D building: what the picker below is for, and the complex in three
          figures (the building's own data, the same as the contact section's) */}
      <section className="lead-in">
        <h2>{t.home.title}</h2>
        <dl className="lead-in-stats">
          {(
            [
              [capacity.apartments, t.callback.apartments],
              [FLOOR_MAX, t.callback.storeys],
              [capacity.heatedParking, t.callback.parking],
            ] as const
          ).map(([n, label]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{n}</dd>
            </div>
          ))}
        </dl>
      </section>

      <FloorPicker>
        <h2>{t.home.title}</h2>
        <p className="lead">{t.home.lead}</p>
      </FloorPicker>

      <section className="explore" id="explore">
        <div className="centre-head fx">
          <h2>{t.explore.heading}</h2>
          <p className="lead">{t.explore.lead}</p>
        </div>
        {/* the real view from the windows, set apart from the cards below: the photograph and its seasons in turn
            (globals.css .views-band; the photograph alone for reduced motion), opening the same view */}
        <Link className="views-band fx" href={`/${locale}/views?tower=B&floor=16&apt=6`}>
          <span className="views-band-pics" aria-hidden="true">
            {BAND_SEASONS.map((se, i) => (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                key={se}
                src={bandPic(se, 1600)}
                srcSet={`${bandPic(se, 960)} 960w, ${bandPic(se, 1600)} 1600w`}
                sizes="(max-width: 80rem) 100vw, 80rem"
                alt=""
                width={1600}
                height={900}
                loading="lazy"
                style={{ '--i': i } as React.CSSProperties}
              />
            ))}
          </span>
          <span className="views-band-body">
            <span className="real-badge">{t.explore.views.badge}</span>
            <b>{t.explore.views.title}</b>
            <span className="views-band-line">{t.explore.views.line}</span>
            <span className="views-band-where">{t.explore.views.where}</span>
            <span className="pill pill-primary">{t.explore.views.cta} →</span>
          </span>
        </Link>
        <ul className="explore-cards">
          {explore.map(({ key, img, href }) => {
            const item = t.explore[key];
            return (
              <li key={key} className="fx">
                <Link className="explore-card" href={href} data-clip-host>
                  <img src={`/media/renders/${img}.webp`} alt="" width={1920} height={1080} loading="lazy" />
                  {/* the same render come to life: traffic, people and birds, on hover (HoverClip) */}
                  <HoverClip src={`/media/clips/${img}.mp4`} />
                  <span className="explore-body">
                    <b>{item.title}</b>
                    <span>{item.line}</span>
                    <span className="explore-go">{fmt(item.cta, { id: showUnit?.id ?? '' })}</span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="layouts" id="layouts">
        <div className="centre-head fx">
          <h2>{t.home.layoutsHeading}</h2>
          <p className="lead">{t.home.layoutsLead}</p>
        </div>
        {/* one card per type, in a row that scrolls sideways on narrow screens */}
        <ul className="types">
          {apartmentTypes.map(({ plans, layout: id }) => {
            const layout = layouts[id];
            const ofType = units.filter((u) => plans.includes(u.plan));
            const example = ofType.find((u) => u.layout === id) ?? ofType[0];
            const photo = planPhotos[plans[0]];
            return (
              <li key={id} className="type fx" data-clip-host style={{ '--flat': flatColors[plans[0]] } as React.CSSProperties}>
                {/* the apartment furnished, seen from above (the rendered 360° tour's top view), all three at one
                    scale; the architect's drawn plan if there is no render */}
                <div className="type-plan" aria-hidden="true">
                  {photo ? (
                    <svg className="plan-svg" viewBox={`0 0 ${picW} ${picH}`}>
                      <image href={photo.src} x={(picW - photo.w) / 2} y={(picH - photo.h) / 2} width={photo.w} height={photo.h} />
                    </svg>
                  ) : (
                    <svg className="plan-svg" viewBox={`-0.6 -0.6 ${planW + 1.2} ${planD + 1.2}`}>
                      <PlanGroup layout={layout} tx={{ ox: (planW - layout.w) / 2, sx: 1, oz: (planD - layout.d) / 2, sz: 1 }} />
                    </svg>
                  )}
                  {/* on hover, people living in this apartment type: an AI scene made from the layout's own
                      rendered living room (public/media/life/<layout>), labelled as illustrative */}
                  <HoverClip src={`/media/life/${id}.mp4`} poster={`/media/life/${id}.webp`} />
                  <span className="type-life-label">{t.home.lifeLabel}</span>
                </div>
                <div className="type-body">
                  <h3>
                    {t.beds[layout.bedrooms as 1 | 2 | 3]}
                    {layout.bathrooms > 1 ? `, ${t.baths[2]}` : ''}
                  </h3>
                  <p className="type-plans">{fmt(t.home.layoutN, { a: plans[0], b: plans[1] })}</p>
                  <dl className="type-facts">
                    <div>
                      <dt>{t.home.colArea}</dt>
                      <dd>{m(layoutArea(layout))} m²</dd>
                    </div>
                    <div>
                      <dt>{t.home.colCeiling}</dt>
                      <dd>{fmt(t.home.ceilingUpTo, { h: m(maxCeiling(layout)) })}</dd>
                    </div>
                    <div>
                      <dt>{t.home.colCount}</dt>
                      <dd>{ofType.length}</dd>
                    </div>
                  </dl>
                  {example && (
                    <Link className="button" href={`/${locale}/apartments/${example.id}`}>
                      {fmt(t.home.viewOne, { id: example.id })}
                    </Link>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
        <p className="note centre-note">{t.home.layoutsNote}</p>
      </section>

      <section className="site" id="site">
        <div className="fx">
          <h2>{t.home.siteHeading}</h2>
          <p className="lead">{t.home.siteLead}</p>
          <dl className="facts">
            {(
              [
                [t.home.factApartments, String(capacity.apartments)],
                [t.home.factPublic, `${capacity.publicArea.toLocaleString('en-US')} m²`],
                [t.home.factFootprint, `${capacity.footprint.toLocaleString('en-US')} m²`],
                [t.home.factParking, fmt(t.home.factParkingValue, { heated: capacity.heatedParking, outdoor: capacity.outdoorParking })],
              ] as const
            ).map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </div>
        {/* the plan framed like the architect's drawing sheet, with its title block */}
        <figure className="sheet fx">
          <div className="sheet-drawing">
            <SitePlan t={t} />
          </div>
          <figcaption className="title-block">
            <dl>
              <div className="title-block-wide">
                <dt>{t.home.sheetProject}</dt>
                <dd>{t.home.projectFull}</dd>
              </div>
              <div>
                <dt>{t.home.sheetAddress}</dt>
                <dd>{t.home.address}</dd>
              </div>
              <div>
                <dt>{t.home.sheetDrawing}</dt>
                <dd>{t.home.siteHeading}</dd>
              </div>
            </dl>
          </figcaption>
        </figure>
      </section>

      {/* the close: the building in three numbers, then a call back from the sales office. id="contact": the
          header's Contact link and an apartment's "Book a viewing" (while there is no sales phone) land here */}
      <section className="callback" id="contact">
        <div className="callback-head fx">
          <p className="callback-kicker">{t.callback.kicker}</p>
          <h2>{t.callback.heading}</h2>
          <p className="lead">{t.callback.lead}</p>
          <dl className="callback-stats">
            {(
              [
                [capacity.apartments, t.callback.apartments],
                [FLOOR_MAX, t.callback.storeys],
                [capacity.heatedParking, t.callback.parking],
              ] as const
            ).map(([n, label]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{n}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div className="callback-card fx">
          <CallbackForm />
        </div>
      </section>

      <footer className="site-footer">
        <p className="footer-name">{t.site.name}</p>
        <p>
          {t.home.address}
          {SALES_PHONE && (
            <>
              {' · '}
              <a href={`tel:${SALES_PHONE.replace(/\s/g, '')}`}>{fmt(t.site.sales, { phone: SALES_PHONE })}</a>
            </>
          )}
        </p>
        <nav className="footer-links" aria-label={t.footer.explore}>
          <a href="#floors">{t.nav.floors}</a>
          <a href="#explore">{t.nav.explore}</a>
          <a href="#layouts">{t.nav.layouts}</a>
          <a href="#site">{t.home.siteHeading}</a>
          <Link href={`/${locale}/info`}>{t.nav.info}</Link>
          <Link href={`/${locale}/floors/A/1`}>{t.home.podiumTab}</Link>
          <Link href={`/${locale}/floors/A/B1`}>{t.basement.name}</Link>
        </nav>
        <p>
          {t.home.projectFull} · {t.home.developer} · {t.home.architect}
        </p>
        <p className="footer-note">{t.site.footer}</p>
      </footer>

      {/* last, so its effect runs after the whole page has hydrated */}
      <Motion />
    </main>
  );
}
