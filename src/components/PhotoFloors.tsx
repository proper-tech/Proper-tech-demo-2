'use client';

import { ROOF_FLOOR } from '@/data/roof';
import { FLOOR_MAX, FLOOR_MIN } from '@/data/building';
import type { BlockId, TowerId } from '@/data/types';
import { fmt } from '@/i18n/config';
import { useI18n } from '@/i18n/I18nProvider';
import type { FloorKey } from './three/BuildingScene';

/** The still the floors are drawn on: the home page's sunset picture (2400 x 1792), the complex from the west.
 *  Block B, the northern tower, is on the left; C on the right; the podium (A) in front; block D on the right. */
const PHOTO = '/media/hero-sunset-2400.webp';
const W = 2400;
const H = 1792;

/**
 * Each tower's floors, measured on the picture: three upright lines down its facade (the far left edge, the
 * rounded corner nearest the camera and the far right edge), each with the height, in the picture's pixels, of
 * the top of floor 16 (the underside of the roof) and of the bottom of floor 4 (the podium roof). The slab lines
 * in between are evenly spaced down each line (measured: within a few pixels) and straight from line to line, so
 * a floor is the band between two of them, its slant the picture's own perspective.
 */
const EDGES: Record<TowerId, [x: number, top: number, bottom: number][]> = {
  B: [
    [482, 236, 1135],
    [625, 154, 1160],
    [1092, 225, 1120],
  ],
  C: [
    [1336, 300, 1098],
    [1600, 262, 1105],
    [1912, 298, 1095],
  ],
};
const STOREYS = FLOOR_MAX - FLOOR_MIN + 1;

/** The band of a tower floor (4-16), or of its technical floor on the roof (ROOF_FLOOR), as SVG points. */
function band(tower: TowerId, floor: number) {
  const edges = EDGES[tower];
  // index of the slab line from the top: 0 is the underside of the roof, STOREYS the podium roof
  const at = (k: number) => edges.map(([x, top, bottom]) => [x, top + ((bottom - top) * k) / STOREYS] as const);
  const roof = floor === ROOF_FLOOR;
  const upper = roof ? at(-0.9) : at(FLOOR_MAX - floor);
  const lower = roof ? at(0) : at(FLOOR_MAX - floor + 1);
  return [...upper, ...lower.reverse()].map(([x, y]) => `${x},${y.toFixed(1)}`).join(' ');
}

/** The podium and block D, whole, as outlines: pointing at one picks its tab in the lift panel. */
const BLOCKS: Record<'A' | 'D', string> = {
  A: '470,1150 780,1150 1000,1135 1330,1120 1720,1110 1900,1120 1900,1390 1720,1395 1330,1410 1150,1500 980,1510 780,1500 560,1450 470,1390',
  D: '1915,1040 2290,1050 2290,1290 1915,1300',
};

type Props = {
  hovered: FloorKey | null;
  onHover: (key: FloorKey | null) => void;
  onOpen: (key: FloorKey) => void;
  onPick: (block: BlockId) => void;
};

/**
 * The floor picker's photo view: the complex as a photograph rather than the 3D model, every apartment floor of
 * both towers a band on it to point at and click, as on a developer's sales screen. It shares the 3D view's
 * hovered floor both ways, so pointing at a lift button lights the floor on the picture too.
 */
export function PhotoFloors({ hovered, onHover, onOpen, onPick }: Props) {
  const { t } = useI18n();
  const floorsOf = Array.from({ length: STOREYS }, (_, i) => FLOOR_MAX - i);
  return (
    <svg className="photo-floors" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice" role="group" aria-label={t.home.viewPhoto}>
      <image href={PHOTO} width={W} height={H} />
      {(['A', 'D'] as const).map((id) => (
        <polygon
          key={id}
          points={BLOCKS[id]}
          className={`photo-block${hovered?.tower === id ? ' is-hovered' : ''}`}
          onPointerEnter={() => onHover({ tower: id, floor: 1 })}
          onPointerLeave={() => onHover(null)}
          onClick={() => onPick(id)}
        >
          <title>{fmt(t.home.towerN, { t: id })}</title>
        </polygon>
      ))}
      {(['B', 'C'] as const).map((tower) =>
        [ROOF_FLOOR, ...floorsOf].map((floor) => {
          const key = { tower, floor };
          const on = hovered?.tower === tower && hovered.floor === floor;
          return (
            <polygon
              key={`${tower}${floor}`}
              points={band(tower, floor)}
              className={`photo-floor${on ? ' is-hovered' : ''}`}
              onPointerEnter={() => onHover(key)}
              onPointerLeave={() => onHover(null)}
              onClick={() => onOpen(key)}
            >
              <title>{`${fmt(t.home.towerN, { t: tower })} · ${floor === ROOF_FLOOR ? t.roof.button : fmt(t.home.floorN, { n: floor })}`}</title>
            </polygon>
          );
        }),
      )}
    </svg>
  );
}
