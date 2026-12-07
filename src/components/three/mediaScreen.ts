// The media screen on the podium's street corner (scripts/build-model.py, build_screen). In the model it carries
// a baked wavy gradient, which from the street read as a fault in the model rather than as a screen. As the
// model loads it becomes a dark glass panel showing the home page's three living-room pictures in turn, like an
// advert for the homes, through a fine grid of LED dots, with the project's logo at one end. Nothing is
// re-exported: the pictures and the logo are already on the site, and they add about 150 KB. The architect's
// renders were tried first and left out: they show the screen itself and other brands' logos on the podium.
//
// The screen shows pictures and no words, so it needs no translation. Under prefers-reduced-motion it holds
// the first picture instead of changing every few seconds.

import { CanvasTexture, type Mesh, type MeshStandardMaterial, type Object3D, SRGBColorSpace } from 'three';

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
        still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        SLIDES.forEach((src, i) => load(src, (img) => { slides[i] = img; drawn = ''; draw(0, 0); }));
        load(LOGO, (img) => { logo = img; drawn = ''; draw(0, 0); });
        draw(0, 0);
      }
      if (mat.emissiveMap === texture) continue;
      // switched off, a screen is near-black glass: the picture is all light (emissive), and the dark,
      // fairly smooth surface still takes a soft reflection of the sky in the day
      mat.map = null;
      mat.color.set('#060708');
      mat.emissive.set('#ffffff');
      mat.emissiveMap = texture;
      mat.roughness = 0.32;
      mat.metalness = 0;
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
