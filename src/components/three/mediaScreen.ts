// The media screen on the podium's street corner (scripts/build-model.py, build_screen). In the model it carries
// a baked wavy gradient, which from the street read as a fault in the model rather than as a screen. As the
// model loads it becomes a dark glass panel showing the home page's three living-room pictures in turn, like an
// advert for the homes, through a fine grid of LED dots, with the project's logo at one end. Nothing is
// re-exported: the pictures and the logo are already on the site, and they add about 150 KB. The architect's
// renders were tried first and left out: they show the screen itself and other brands' logos on the podium.
//
// The screen shows pictures and no words, so it needs no translation. Under prefers-reduced-motion it holds
// the first picture instead of changing every few seconds.
//
// The screen curves round the corner on the tower's radius (3.85 m), but the podium under it has a square
// corner, which stood 1.35 m out through the curve and cut the screen in two from the street. The screen is
// rebuilt here on the same two straight runs, meeting round a 0.5 m radius that clears the podium's corner,
// with its top and bottom lips taken round with it, so it reads as one panel wrapping the corner.

import {
  BufferGeometry,
  CanvasTexture,
  DoubleSide,
  Float32BufferAttribute,
  Matrix4,
  Mesh,
  type MeshStandardMaterial,
  type Object3D,
  SRGBColorSpace,
  Vector3,
} from 'three';

const SLIDES = ['/media/life/A.webp', '/media/life/B.webp', '/media/life/C.webp'];
const LOGO = '/logo/sebotse-96.png';
/** The canvas, in the screen's own proportions: about 25 m round the corner by 6.2 m high. */
const W = 2048;
const H = 512;
/** Seconds each picture holds, and how long one takes to fade into the next. */
const HOLD = 7;
const FADE = 1.2;
/** Spacing of the LED dots on the canvas, in pixels (about 5 cm on the real screen). */
const PITCH = 4;

let texture: CanvasTexture | null = null;
let ctx: CanvasRenderingContext2D | null = null;
let grid: HTMLCanvasElement | null = null;
const slides: (HTMLImageElement | null)[] = SLIDES.map(() => null);
let logo: HTMLImageElement | null = null;
let still = false;
/** What the canvas shows now (slide index and fade), so it is redrawn only when that changes. */
let drawn = '';

function load(src: string, done: (img: HTMLImageElement) => void) {
  const img = new Image();
  img.decoding = 'async';
  img.onload = () => done(img);
  img.src = src;
}

/** A transparent canvas with the dark gaps between the LED dots, laid over every picture. */
function makeGrid() {
  const g = document.createElement('canvas');
  g.width = W;
  g.height = H;
  const c = g.getContext('2d');
  if (!c) return null;
  c.fillStyle = 'rgba(0, 0, 0, 0.28)';
  for (let x = 0; x < W; x += PITCH) c.fillRect(x, 0, 1, H);
  for (let y = 0; y < H; y += PITCH) c.fillRect(0, y, W, 1);
  return g;
}

/** Draws a picture to fill the canvas, cut to the screen's wide band round its middle. */
function cover(c: CanvasRenderingContext2D, img: HTMLImageElement, alpha: number) {
  const s = Math.max(W / img.width, H / img.height);
  const w = img.width * s;
  const h = img.height * s;
  c.globalAlpha = alpha;
  c.drawImage(img, (W - w) / 2, (H - h) * 0.45, w, h);
  c.globalAlpha = 1;
}

function draw(index: number, fade: number) {
  if (!ctx || !texture) return;
  const key = `${index}:${fade.toFixed(2)}:${slides.map((s) => (s ? 1 : 0)).join('')}:${logo ? 1 : 0}`;
  if (key === drawn) return;
  drawn = key;
  const c = ctx;
  c.fillStyle = '#05070a';
  c.fillRect(0, 0, W, H);
  const a = slides[index % slides.length];
  const b = slides[(index + 1) % slides.length];
  if (a) cover(c, a, 1);
  if (b && fade > 0) cover(c, b, fade);
  // a dark band at the logo's end, so the logo stands clear of any picture
  const band = c.createLinearGradient(0, 0, W * 0.32, 0);
  band.addColorStop(0, 'rgba(5, 7, 10, 0.92)');
  band.addColorStop(0.55, 'rgba(5, 7, 10, 0.7)');
  band.addColorStop(1, 'rgba(5, 7, 10, 0)');
  c.fillStyle = band;
  c.fillRect(0, 0, W * 0.32, H);
  if (logo) {
    const size = H * 0.42;
    c.drawImage(logo, H * 0.28, (H - size) / 2, size, size);
  }
  if (grid) c.drawImage(grid, 0, 0);
  texture.needsUpdate = true;
}

/** Puts the screen's picture on the model's "Media Screen" material. Safe to call more than once. */
export function dressMediaScreen(root: Object3D) {
  if (typeof document === 'undefined') return;
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh) return;
    for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      if (m.name.replace(/\.\d{3}$/, '') !== 'Media Screen' || !('emissive' in m)) continue;
      const mat = m as MeshStandardMaterial;
      if (!texture) {
        const canvas = document.createElement('canvas');
        canvas.width = W;
        canvas.height = H;
        ctx = canvas.getContext('2d');
        grid = makeGrid();
        texture = new CanvasTexture(canvas);
        texture.colorSpace = SRGBColorSpace;
        texture.anisotropy = 4;
        // glTF texture coordinates start at the top of a picture, and the screen's run from its street end
        // towards the corner, which is right to left for someone facing it: so the canvas is not flipped
        // upside down as other canvases are, and is read back to front
        texture.flipY = false;
        texture.repeat.set(-1, 1);
        texture.offset.set(1, 0);
        still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        SLIDES.forEach((src, i) => load(src, (img) => { slides[i] = img; drawn = ''; draw(0, 0); }));
        load(LOGO, (img) => { logo = img; drawn = ''; draw(0, 0); });
        draw(0, 0);
      }
      if (mat.emissiveMap === texture) continue;
      squareCorner(mesh, root);
      // switched off, a screen is near-black glass: the picture is all light (emissive), and the dark,
      // fairly smooth surface still takes a soft reflection of the sky in the day
      mat.map = null;
      mat.color.set('#060708');
      mat.emissive.set('#ffffff');
      mat.emissiveMap = texture;
      mat.roughness = 0.32;
      mat.metalness = 0;
      mat.side = DoubleSide;
      mat.needsUpdate = true;
    }
  });
}

/** Moves the pictures on; called every frame with the scene's clock in seconds. */
export function tickMediaScreen(seconds: number) {
  if (!texture || still) return;
  const cycle = HOLD + FADE;
  const index = Math.floor(seconds / cycle);
  const into = seconds - index * cycle;
  draw(index, into > HOLD ? (into - HOLD) / FADE : 0);
}

// ---- one panel round the corner ----

/** Radius the screen turns the corner on, and the lips' reach behind and in front of it (metres). */
const TURN = 0.5;
const LIP_IN = 0.15;
const LIP_OUT = 0.43;
/** The lips' heights below and above the screen, as build-model.py has them (4.6 m up to the screen, 0.9 m above). */
const LIP_BELOW = 0.72;
const LIP_ABOVE = 0.93;

/** The screen's mesh, rebuilt with a tight corner, and a lip mesh above and below it. */
function squareCorner(mesh: Mesh, root: Object3D) {
  const pos = mesh.geometry.getAttribute('position');
  if (!pos) return;
  root.updateMatrixWorld(true);
  const world = mesh.matrixWorld;
  const toLocal = new Matrix4().copy(world).invert();
  const v = new Vector3();
  let y0 = Infinity;
  let y1 = -Infinity;
  const top: [number, number][] = [];
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i).applyMatrix4(world);
    y0 = Math.min(y0, v.y);
    y1 = Math.max(y1, v.y);
  }
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i).applyMatrix4(world);
    if (v.y > y1 - 0.01 && !top.some((q) => Math.hypot(q[0] - v.x, q[1] - v.z) < 0.01)) top.push([v.x, v.z]);
  }
  if (top.length < 4) return;
  // the run's two ends are the points furthest apart; each end's nearest neighbour gives its straight run
  let a = 0;
  let b = 1;
  for (let i = 0; i < top.length; i++)
    for (let j = i + 1; j < top.length; j++)
      if (Math.hypot(top[i][0] - top[j][0], top[i][1] - top[j][1]) > Math.hypot(top[a][0] - top[b][0], top[a][1] - top[b][1])) { a = i; b = j; }
  // keep the run's own direction (from the end with the smaller x, as the old texture coordinates ran)
  if (top[b][0] < top[a][0]) [a, b] = [b, a];
  const nearest = (k: number) => {
    let n = -1;
    top.forEach((p, i) => { if (i !== k && (n < 0 || Math.hypot(p[0] - top[k][0], p[1] - top[k][1]) < Math.hypot(top[n][0] - top[k][0], top[n][1] - top[k][1]))) n = i; });
    return top[n];
  };
  const P0 = top[a];
  const P1 = top[b];
  const unit = (p: [number, number], q: [number, number]): [number, number] => {
    const l = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1;
    return [(q[0] - p[0]) / l, (q[1] - p[1]) / l];
  };
  const d0 = unit(P0, nearest(a));           // along the first run, towards the corner
  const d1 = unit(nearest(b), P1);           // along the second run, away from the corner
  const reach = (P1[0] - P0[0]) * d0[0] + (P1[1] - P0[1]) * d0[1];
  const corner: [number, number] = [P0[0] + d0[0] * reach, P0[1] + d0[1] * reach];
  // the line through the corner: the first run, a quarter turn, the second run
  const line: [number, number][] = [P0];
  const c: [number, number] = [corner[0] - d0[0] * TURN + d1[0] * TURN, corner[1] - d0[1] * TURN + d1[1] * TURN];
  for (let k = 0; k <= 8; k++) {
    const t = (k / 8) * (Math.PI / 2);
    // from pointing back along d1 (start of the turn) to pointing back along d0 (its end)
    line.push([c[0] - d1[0] * TURN * Math.cos(t) + d0[0] * TURN * Math.sin(t), c[1] - d1[1] * TURN * Math.cos(t) + d0[1] * TURN * Math.sin(t)]);
  }
  line.push(P1);
  // outward: away from the corner's inside (the turn's centre)
  const outward = (i: number): [number, number] => {
    const [x, z] = line[i];
    const prev = line[Math.max(0, i - 1)];
    const next = line[Math.min(line.length - 1, i + 1)];
    const [tx, tz] = unit(prev, next);
    let nx = tz;
    let nz = -tx;
    if (nx * (x - c[0]) + nz * (z - c[1]) < 0) { nx = -nx; nz = -nz; }
    return [nx, nz];
  };
  const lengths = [0];
  for (let i = 1; i < line.length; i++) lengths.push(lengths[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
  const total = lengths[lengths.length - 1];
  const local = (x: number, y: number, z: number) => v.set(x, y, z).applyMatrix4(toLocal).toArray();

  // the screen: a ribbon from y0 to y1; v runs from 0 at the top to 1 at the foot, as glTF's do
  const sp: number[] = [];
  const su: number[] = [];
  for (let i = 0; i < line.length - 1; i++) {
    const [ax, az] = line[i];
    const [bx, bz] = line[i + 1];
    const ua = lengths[i] / total;
    const ub = lengths[i + 1] / total;
    sp.push(...local(ax, y0, az), ...local(bx, y0, bz), ...local(bx, y1, bz), ...local(ax, y0, az), ...local(bx, y1, bz), ...local(ax, y1, az));
    su.push(ua, 1, ub, 1, ub, 0, ua, 1, ub, 0, ua, 0);
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(sp, 3));
  g.setAttribute('uv', new Float32BufferAttribute(su, 2));
  g.computeVertexNormals();
  mesh.geometry = g;

  // the lips: a box section round the same line, below and above the screen
  const lipMaterial = mesh.parent?.children
    .map((o) => (o as Mesh).material)
    .find((m) => m && !Array.isArray(m) && m.name.startsWith('Facade White')) as MeshStandardMaterial | undefined;
  if (!lipMaterial || !mesh.parent) return;
  const lp: number[] = [];
  const quad = (p: number[], q: number[], r: number[], s2: number[]) => lp.push(...p, ...q, ...r, ...p, ...r, ...s2);
  // the lips run 0.4 m past each end of the screen, as the old ones did
  const ext: [number, number][] = [[P0[0] - d0[0] * 0.4, P0[1] - d0[1] * 0.4], ...line, [P1[0] + d1[0] * 0.4, P1[1] + d1[1] * 0.4]];
  const extOut = [outward(0), ...line.map((_, i) => outward(i)), outward(line.length - 1)];
  for (const [lo, hi] of [[y0 - LIP_BELOW, y0], [y1, y1 + LIP_ABOVE]]) {
    for (let i = 0; i < ext.length - 1; i++) {
      const at = (k: number, off: number, y: number) => local(ext[k][0] + extOut[k][0] * off, y, ext[k][1] + extOut[k][1] * off);
      quad(at(i, LIP_OUT, lo), at(i + 1, LIP_OUT, lo), at(i + 1, LIP_OUT, hi), at(i, LIP_OUT, hi));        // face
      quad(at(i, -LIP_IN, hi), at(i, LIP_OUT, hi), at(i + 1, LIP_OUT, hi), at(i + 1, -LIP_IN, hi));        // top
      quad(at(i, -LIP_IN, lo), at(i + 1, -LIP_IN, lo), at(i + 1, LIP_OUT, lo), at(i, LIP_OUT, lo));        // underside
    }
  }
  const lg = new BufferGeometry();
  lg.setAttribute('position', new Float32BufferAttribute(lp, 3));
  lg.computeVertexNormals();
  // the old lips' cream comes from a picture laid on with their own texture coordinates, which these
  // new faces do not have, so the lips take that cream as a plain colour (sampled off the old lips)
  const lipMat = lipMaterial.clone();
  lipMat.map = null;
  lipMat.aoMap = null;
  lipMat.color.set('#ece5d7');
  lipMat.side = DoubleSide;
  const lips = new Mesh(lg, lipMat);
  lips.name = 'Media Screen Lips';
  lips.castShadow = lips.receiveShadow = true;
  lips.position.copy(mesh.position);
  lips.quaternion.copy(mesh.quaternion);
  lips.scale.copy(mesh.scale);
  mesh.parent.add(lips);
}
