'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { FLOOR_MAX, FLOOR_MIN, floorLevel, getFloor, getUnit, towers, units } from '@/data/building';
import { layouts } from '@/data/layouts';
import type { Facing, Unit } from '@/data/types';
import { fmt, roomName } from '@/i18n/config';
import { useI18n } from '@/i18n/I18nProvider';
import { layoutArea, listedRooms, m, roomArea } from '@/lib/geometry';
import { ApartmentPlan } from './Plan2D';

/**
 * Two apartments side by side: plan, size, floor, which way the windows face, and every room's area. A buyer
 * choosing between two homes otherwise has to keep one in their head while looking at the other.
 *
 * The pair travels in the address (?a=B801&b=C1204), so a comparison can be shared or bookmarked; the
 * apartment page links here with its own apartment as `a`. Everything shown comes from the same data as the
 * apartment pages (data/building.ts, data/layouts.ts): nothing is entered here.
 */

/** Morning sun comes in on the east faces, evening sun on the west (as in lib/unitFilter.ts). */
const MORNING: Record<Facing, boolean> = { NE: true, E: true, SE: true, NW: false, W: false, SW: false };

const floorNumbers = Array.from({ length: FLOOR_MAX - FLOOR_MIN + 1 }, (_, i) => FLOOR_MIN + i);

/** The apartment at the same position on another floor or tower, or that floor's first one. */
const moved = (from: Unit, tower: string, floor: number): Unit => {
  const list = getFloor(tower, floor)?.units ?? [];
  return list.find((u) => u.pos === from.pos) ?? list[0] ?? from;
};

function Side({ unit, other, onChange, label }: { unit: Unit; other: Unit; onChange: (u: Unit) => void; label: string }) {
  const { locale, t } = useI18n();
  const layout = layouts[unit.layout];
  const rooms = useMemo(() => listedRooms(layout), [layout]);
  const names = useMemo(() => Object.fromEntries(rooms.map((r) => [r.id, roomName(t, r)])), [rooms, t]);
  const area = layoutArea(layout);
  const otherLayout = layouts[other.layout];
  // the larger or higher of the two is marked, so the difference reads at a glance
  const more = (mine: number, theirs: number) => (mine > theirs ? 'is-more' : undefined);
  return (
    <section className="compare-side" aria-label={label}>
      <div className="compare-pick">
        <label>
          <span>{t.compare.block}</span>
          <select value={unit.tower} onChange={(e) => onChange(moved(unit, e.target.value, unit.floor))}>
            {towers.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>{t.compare.floor}</span>
          <select value={unit.floor} onChange={(e) => onChange(moved(unit, unit.tower, Number(e.target.value)))}>
            {floorNumbers.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>{t.compare.apartment}</span>
          <select value={unit.id} onChange={(e) => onChange(getUnit(e.target.value) ?? unit)}>
            {(getFloor(unit.tower, unit.floor)?.units ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.id} · {fmt(t.apt.planN, { p: u.plan })}
              </option>
            ))}
          </select>
        </label>
      </div>
      <h2>{fmt(t.apt.title, { id: unit.id })}</h2>
      <div className="compare-plan">
        <ApartmentPlan layout={layout} names={names} />
      </div>
      <dl className="compare-facts">
        <div>
          <dt>{t.compare.plan}</dt>
          <dd>{unit.plan}</dd>
        </div>
        <div className={more(area, layoutArea(otherLayout))}>
          <dt>{t.apt.colArea}</dt>
          <dd>{m(area)} m²</dd>
        </div>
        <div className={more(layout.bedrooms, otherLayout.bedrooms)}>
          <dt>{t.find.beds}</dt>
          <dd>{layout.bedrooms}</dd>
        </div>
        <div className={more(layout.bathrooms, otherLayout.bathrooms)}>
          <dt>{t.compare.baths}</dt>
          <dd>{layout.bathrooms}</dd>
        </div>
        <div className={more(unit.floor, other.floor)}>
          <dt>{t.compare.floor}</dt>
          <dd>
            {unit.floor} <small>{fmt(t.compare.height, { n: m(floorLevel(unit.floor)) })}</small>
          </dd>
        </div>
        <div>
          <dt>{t.compare.facing}</dt>
          <dd>{t.facing[unit.facing]}</dd>
        </div>
        <div>
          <dt>{t.find.sun}</dt>
          <dd>{MORNING[unit.facing] ? t.find.am : t.find.pm}</dd>
        </div>
      </dl>
      <table className="rooms compare-rooms">
        <thead>
          <tr>
            <th>{t.apt.colRoom}</th>
            <th>{t.apt.colArea}</th>
          </tr>
        </thead>
        <tbody>
          {rooms.map((r) => (
            <tr key={r.id}>
              <th scope="row">{names[r.id]}</th>
              <td>{m(roomArea(r, layout))} m²</td>
            </tr>
          ))}
        </tbody>
      </table>
      <Link className="button" href={`/${locale}/apartments/${unit.id}`}>
        {fmt(t.compare.open, { id: unit.id })}
      </Link>
    </section>
  );
}

export function CompareExperience() {
  const { t } = useI18n();
  // Before the address is read: the first apartment, and the first one of another plan beside it.
  const [a, setA] = useState<Unit>(units[0]);
  const [b, setB] = useState<Unit>(() => units.find((u) => u.plan !== units[0].plan) ?? units[0]);
  useEffect(() => {
    const q = new URLSearchParams(location.search);
    const first = getUnit(q.get('a') ?? '');
    const second = getUnit(q.get('b') ?? '');
    if (first) setA(first);
    if (second) setB(second);
    // only one given (the apartment page's link): put a different plan on the same floor beside it
    else if (first) setB(getFloor(first.tower, first.floor)?.units.find((u) => u.plan !== first.plan) ?? first);
  }, []);
  // the address follows the pair, so the comparison can be shared as it stands
  const set = (side: 'a' | 'b', u: Unit) => {
    (side === 'a' ? setA : setB)(u);
    const url = new URL(location.href);
    url.searchParams.set('a', side === 'a' ? u.id : a.id);
    url.searchParams.set('b', side === 'b' ? u.id : b.id);
    history.replaceState(history.state, '', url);
  };
  return (
    <div className="compare">
      <header className="compare-head">
        <h1>{t.compare.title}</h1>
        <p>{t.compare.lead}</p>
      </header>
      <div className="compare-grid">
        <Side unit={a} other={b} onChange={(u) => set('a', u)} label={fmt(t.apt.title, { id: a.id })} />
        <Side unit={b} other={a} onChange={(u) => set('b', u)} label={fmt(t.apt.title, { id: b.id })} />
      </div>
    </div>
  );
}
