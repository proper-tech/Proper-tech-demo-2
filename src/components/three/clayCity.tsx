'use client';

// The city round the site as a plain clay massing model, like an architect's site model: the OpenStreetMap
// buildings within 1 km extruded to their heights, and the streets as flat ribbons, from
// public/models/city-clay.json (scripts/clay-city.mjs; map data © OpenStreetMap contributors). Built here in
// the browser from outlines, so the file is small and a new map export needs no Blender run.

import { useEffect, useMemo, useState } from 'react';
import {
  BufferGeometry,
  DoubleSide,
  ExtrudeGeometry,
  Float32BufferAttribute,
  MeshStandardMaterial,
  Shape,
  Vector2,
} from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

// ?v= changes with every new export: browsers keep /models for up to 8 days (next.config.ts)
const CLAY_URL = '/models/city-clay.json?v=2026-12-07-pin';
/** The clay colours: buildings, streets and the open ground (all matte, no maps). */
const CLAY = { building: '#DAD8D3', street: '#BBBAB6', ground: '#C9C7C2' };
/** The ground's level (below the site's street model, +0.02, and its lawns, 0); the streets sit just above it. */
const GROUND_Y = -0.15;
const STREET_Y = -0.08;

type Data = { buildings: number[][]; roads: number[][] };
const noRaycast = () => {};
// double-sided: the street ribbons are wound either way round
const clay = (color: string) => new MeshStandardMaterial({ color, roughness: 0.95, metalness: 0, side: DoubleSide });

/** Every building, its outline (site frame: x east, y north) extruded from the ground to its height. */
function buildingGeometry(list: number[][]) {
  const parts: BufferGeometry[] = [];
  for (const [h, ...flat] of list) {
    const pts: Vector2[] = [];
    for (let i = 0; i < flat.length; i += 2) pts.push(new Vector2(flat[i], flat[i + 1]));
    const g = new ExtrudeGeometry(new Shape(pts), { depth: h - GROUND_Y, bevelEnabled: false });
    // the extrusion runs along +z: turned so it runs up (+y), with the plan's north (y) to three's -z
    g.rotateX(-Math.PI / 2);
    g.translate(0, GROUND_Y, 0);
    g.deleteAttribute('uv');
    parts.push(g);
  }
  const merged = mergeGeometries(parts);
  parts.forEach((g) => g.dispose());
  merged?.computeBoundingSphere();
  return merged;
}

/** Every street as a flat ribbon its width wide, with a round-ish patch at each bend so the corners close. */
function streetGeometry(list: number[][]) {
  const pos: number[] = [];
  const put = (...pts: number[][]) => pts.forEach(([x, y]) => pos.push(x, STREET_Y, -y));
  const quad = (a: number[], b: number[], c: number[], d: number[]) => put(a, c, b, a, d, c);
  for (const [w, ...flat] of list) {
    const hw = w / 2;
    for (let i = 0; i + 3 < flat.length; i += 2) {
      const [x0, y0, x1, y1] = [flat[i], flat[i + 1], flat[i + 2], flat[i + 3]];
      const len = Math.hypot(x1 - x0, y1 - y0);
      if (len < 0.01) continue;
      const nx = (-(y1 - y0) / len) * hw;
      const ny = ((x1 - x0) / len) * hw;
      quad([x0 - nx, y0 - ny], [x1 - nx, y1 - ny], [x1 + nx, y1 + ny], [x0 + nx, y0 + ny]);
    }
    // the bends: an octagon of the street's width at each inner point
    for (let i = 2; i + 2 < flat.length; i += 2) {
      const [cx, cy] = [flat[i], flat[i + 1]];
      for (let k = 0; k < 8; k++) {
        const a0 = (k / 8) * Math.PI * 2;
        const a1 = ((k + 1) / 8) * Math.PI * 2;
        const rim = (a: number) => [cx + Math.cos(a) * hw, cy + Math.sin(a) * hw];
        put([cx, cy], rim(a1), rim(a0));
      }
    }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(pos, 3));
  g.computeVertexNormals();
  g.computeBoundingSphere();
  return g;
}

/** The clay city and its ground. `show` false hides the city (the ground stays), as the view's toggle asks. */
export function ClayCity({ show = true }: { show?: boolean }) {
  const [data, setData] = useState<Data | null>(null);
  useEffect(() => {
    let live = true;
    fetch(CLAY_URL)
      .then((r) => r.json())
      .then((d: Data) => live && setData(d))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, []);
  const mats = useMemo(
    () => ({ building: clay(CLAY.building), street: clay(CLAY.street), ground: clay(CLAY.ground) }),
    [],
  );
  const geo = useMemo(
    () => data && { buildings: buildingGeometry(data.buildings), streets: streetGeometry(data.roads) },
    [data],
  );
  useEffect(() => () => {
    geo?.buildings?.dispose();
    geo?.streets.dispose();
  }, [geo]);
  return (
    <>
      {geo?.buildings && (
        <mesh geometry={geo.buildings} material={mats.building} visible={show} receiveShadow raycast={noRaycast} />
      )}
      {geo && <mesh geometry={geo.streets} material={mats.street} visible={show} receiveShadow raycast={noRaycast} />}
      <mesh rotation-x={-Math.PI / 2} position-y={GROUND_Y} receiveShadow raycast={noRaycast} material={mats.ground}>
        <planeGeometry args={[3000, 3000]} />
      </mesh>
    </>
  );
}
