import type { Metadata } from 'next';
import { FLOOR_MAX, FLOOR_MIN, capacity } from '@/data/building';
import { accessibleParking, basementSize, blocks, landscaping, norms, planting, ramps } from '@/data/projectInfo';
import { fmt, getDict } from '@/i18n/config';
import { pageMeta } from '@/lib/meta';

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = getDict(locale);
  return pageMeta(locale, '/info', t.info.title, t.info.description);
}

// numbers as the rest of the site writes them: a thousands comma, the decimals as drawn
const num = (n: number) => n.toLocaleString('en-US');

// The legend of the architect's massing diagram, in its colours, in the order of the drawing's own legend.
const LEGEND = [
  ['homes', '#27a7c9'],
  ['retail', '#f5c08a'],
  ['service', '#8a8fd6'],
  ['parking', '#f19a9a'],
  ['play', '#3fbf6a'],
  ['tech', '#c9ccd1'],
] as const;

/**
 * Project information (Мэдээлэл): what the complex is, block by block, in the figures of the architect's
 * schematic design (data/projectInfo.ts and building.ts). Plain text and tables, no 3D, so it reads on any
 * phone and prints.
 */
export default async function InfoPage({ params }: { params: Params }) {
  const { locale } = await params;
  const t = getDict(locale);
  const i = t.info;

  // label, the number, and a small line under it where the number needs one
  const figures: [string, string, string?][] = [
    [i.figBlocks, String(capacity.blocks)],
    [i.figApartments, String(capacity.apartments)],
    [i.figFootprint, `${num(capacity.footprint)} m²`],
    [i.figPublic, `${num(capacity.publicArea)} m²`],
    [i.figHeated, String(capacity.heatedParking)],
    [i.figOutdoor, String(capacity.outdoorParking)],
    [i.figAccessible, String(capacity.accessibleParking), fmt(i.accessibleDetail, { h: accessibleParking.heated, o: accessibleParking.outdoor })],
    [i.figCarRamps, String(ramps.car), `${num(ramps.carArea)} m²`],
    [i.figWheelchairRamps, String(ramps.accessible)],
  ];

  const outdoor: [string, string][] = [
    [i.footpaths, `${num(landscaping.footpaths)} m²`],
    [i.roads, `${num(landscaping.roads)} m²`],
    [i.figOutdoor, String(capacity.outdoorParking)],
    [i.lampPosts, String(landscaping.lampPosts)],
    [i.rubber, `${num(landscaping.rubberSurface)} m²`],
    [i.play, fmt(i.sets, { n: landscaping.playEquipment })],
    [i.exercise, String(landscaping.exerciseEquipment)],
  ];

  const greenery: [string, string][] = [
    [i.hedge, fmt(i.metres, { n: planting.hedge })],
    [i.conifers, String(planting.conifers)],
    [i.spruces, String(planting.spruces)],
    [i.lawn, fmt(i.lawnValue, { n: num(planting.lawn), p: 20 })],
  ];

  const design: [string, string][] = [
    [i.structure, i.structureValue],
    [i.storeysLabel, String(FLOOR_MAX)],
    [i.hotWater, i.hotWaterValue],
    [i.energy, i.energyValue],
    [i.style, i.styleValue],
    [i.normsLabel, norms.join(', ')],
  ];

  return (
    <main className="info-page">
      <header className="info-head">
        <p className="info-kicker">{i.kicker}</p>
        <h1>{t.home.projectFull}</h1>
        <p className="lead">{i.lead}</p>
        <p className="info-by">
          {t.home.developer} · {t.home.architect}
        </p>
      </header>

      <section className="info-section info-massing">
        <div>
          <h2>{i.blocksHeading}</h2>
          <p className="lead">{i.blocksLead}</p>
          <ul className="info-legend">
            {LEGEND.map(([key, colour]) => (
              <li key={key}>
                <span style={{ background: colour }} aria-hidden="true" />
                {i.legend[key]}
              </li>
            ))}
          </ul>
        </div>
        <figure>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/media/info/massing.webp" alt={i.massingAlt} width={974} height={668} />
          <figcaption>{i.massingCaption}</figcaption>
        </figure>
      </section>

      <section className="info-section">
        <ul className="info-blocks">
          {blocks.map((b) => (
            <li key={b.id}>
              <h3>{fmt(i.block, { id: b.id })}</h3>
              <p className="info-dims">
                {fmt(i.storeys, { n: b.storeys })} · {b.size} m
              </p>
              <p>{fmt(i.uses[b.id], { min: FLOOR_MIN, max: FLOOR_MAX, n: capacity.apartments })}</p>
            </li>
          ))}
          <li>
            <h3>{i.basement}</h3>
            <p className="info-dims">
              {fmt(i.storeys, { n: 1 })} · {basementSize} m
            </p>
            <p>{i.uses.basement}</p>
          </li>
        </ul>
      </section>

      <section className="info-section">
        <h2>{i.figuresHeading}</h2>
        <dl className="info-figures">
          {figures.map(([label, value, detail]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>
                {value}
                {detail && <small>{detail}</small>}
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="info-section info-two">
        <div>
          <h2>{i.outdoorHeading}</h2>
          <p className="lead">{i.outdoorLead}</p>
          <InfoTable caption={i.landscapingCaption} rows={outdoor} />
          <InfoTable caption={i.plantingCaption} rows={greenery} />
        </div>
        <div>
          <h2>{i.designHeading}</h2>
          <p className="lead">{i.designLead}</p>
          <InfoTable caption={i.designCaption} rows={design} />
        </div>
      </section>

      <p className="note info-source">{i.source}</p>
    </main>
  );
}

function InfoTable({ caption, rows }: { caption: string; rows: [string, string][] }) {
  return (
    <table className="info-table">
      <caption>{caption}</caption>
      <tbody>
        {rows.map(([label, value]) => (
          <tr key={label}>
            <th scope="row">{label}</th>
            <td>{value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
