// Writes the clay city round the site for the 3D view (three/clayCity.ts): the OpenStreetMap buildings and streets
// of scripts/osm-surroundings.json (from scripts/fetch-osm.py; map data © OpenStreetMap contributors) within 1 km
// of the site, in the site plan's frame, as plain outlines with heights and street centrelines with widths. The
// browser extrudes them, so no model file has to be rebuilt in Blender when the map data changes.
//
//   node scripts/clay-city.mjs [scripts/osm-surroundings.json] [public/models/city-clay.json]
//
// Left out: buildings on the plot (the old buildings the complex replaces) and buildings standing on the street
// model's roads or pavements (public/models/blocks/environment.glb), which are small misfits of the map.
import fs from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const draco3d = require('draco3d');
const [inp = 'scripts/osm-surroundings.json', out = 'public/models/city-clay.json'] = process.argv.slice(2);
const RADIUS = 1000;
// the plot in the site frame (metres, y north): the street model's pavers and concrete, with a metre to spare
const PLOT = { x0: -34, x1: 25, y0: -77, y1: 41 };
// a building with more than this share of its footprint on the street model's streets is a misfit of the map
const ON_STREET = 0.1;

/** The street model's asphalt, kerbs and pavements as a set of 1 m cells ("x,y" in the site frame). */
async function streetCells() {
  const dec = await draco3d.createDecoderModule();
  const b = fs.readFileSync('public/models/blocks/environment.glb');
  const n = b.readUInt32LE(12);
  const j = JSON.parse(b.subarray(20, 20 + n).toString());
  const bin = 20 + n + 8;
  const cells = new Set();
  for (const m of j.meshes)
    for (const p of m.primitives) {
      const name = j.materials[p.material]?.name ?? '';
      const ext = p.extensions?.KHR_draco_mesh_compression;
      if (!ext || !['Env Street Asphalt', 'Env Sidewalk', 'Env Kerb'].includes(name)) continue;
      const view = j.bufferViews[ext.bufferView];
      const data = new Int8Array(b.buffer, b.byteOffset + bin + (view.byteOffset ?? 0), view.byteLength);
      const buf = new dec.DecoderBuffer();
      buf.Init(data, data.length);
      const d = new dec.Decoder();
      const mesh = new dec.Mesh();
      d.DecodeBufferToMesh(buf, mesh);
      const pos = new dec.DracoFloat32Array();
      d.GetAttributeFloatForAllPoints(mesh, d.GetAttributeByUniqueId(mesh, ext.attributes.POSITION), pos);
      const face = new dec.DracoInt32Array();
      // glTF is y up with z south: the site frame's y is -z
      const at = (i) => [pos.GetValue(i * 3), -pos.GetValue(i * 3 + 2)];
      for (let f = 0; f < mesh.num_faces(); f++) {
        d.GetFaceFromMesh(mesh, f, face);
        const [a, c, e] = [0, 1, 2].map((k) => at(face.GetValue(k)));
        const den = (c[1] - e[1]) * (a[0] - e[0]) + (e[0] - c[0]) * (a[1] - e[1]);
        if (Math.abs(den) < 1e-9) continue;
        for (let x = Math.floor(Math.min(a[0], c[0], e[0])); x <= Math.max(a[0], c[0], e[0]); x++)
          for (let y = Math.floor(Math.min(a[1], c[1], e[1])); y <= Math.max(a[1], c[1], e[1]); y++) {
            const u = ((c[1] - e[1]) * (x + 0.5 - e[0]) + (e[0] - c[0]) * (y + 0.5 - e[1])) / den;
            const v = ((e[1] - a[1]) * (x + 0.5 - e[0]) + (a[0] - e[0]) * (y + 0.5 - e[1])) / den;
            if (u >= 0 && v >= 0 && u + v <= 1) cells.add(`${x},${y}`);
          }
      }
    }
  return cells;
}

function inside(x, y, ring) {
  let c = false;
  for (let i = 0, k = ring.length - 1; i < ring.length; k = i++) {
    const [x0, y0] = ring[k];
    const [x1, y1] = ring[i];
    if (y0 > y !== y1 > y && x < ((x1 - x0) * (y - y0)) / (y1 - y0) + x0) c = !c;
  }
  return c;
}

const data = JSON.parse(fs.readFileSync(inp, 'utf8'));
const cells = await streetCells();
const buildings = [];
let onPlot = 0;
let onStreet = 0;
for (const { h, ring } of data.buildings) {
  const xs = ring.map((p) => p[0]);
  const ys = ring.map((p) => p[1]);
  const cx = xs.reduce((s, v) => s + v, 0) / xs.length;
  const cy = ys.reduce((s, v) => s + v, 0) / ys.length;
  if (Math.hypot(cx, cy) > RADIUS) continue;
  // the footprint sampled every metre: on the plot at all, or on the streets in more than a sliver
  let n = 0;
  let plot = 0;
  let street = 0;
  for (let x = Math.floor(Math.min(...xs)); x <= Math.max(...xs); x++)
    for (let y = Math.floor(Math.min(...ys)); y <= Math.max(...ys); y++) {
      if (!inside(x + 0.5, y + 0.5, ring)) continue;
      n++;
      if (x >= PLOT.x0 && x <= PLOT.x1 && y >= PLOT.y0 && y <= PLOT.y1) plot++;
      if (cells.has(`${x},${y}`)) street++;
    }
  if (plot > 0) onPlot++;
  else if (n && street / n > ON_STREET) onStreet++;
  else buildings.push([h, ...ring.flat()]);
}
// streets: every one with a point within reach (the browser draws them as flat ribbons under the street model's own)
const roads = data.roads
  .filter((r) => r.line.some(([x, y]) => Math.hypot(x, y) < RADIUS + 50))
  .map((r) => [r.w, ...r.line.flat()]);
fs.writeFileSync(out, JSON.stringify({ source: data.source, buildings, roads }));
console.log(`${buildings.length} buildings, ${roads.length} streets (${onPlot} on the plot, ${onStreet} on the streets left out) -> ${out}`);
