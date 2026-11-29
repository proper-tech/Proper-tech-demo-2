// Detail for the podium (block A), outside and on its roof court, added on the client to the complex model
// as it loads: no new model to export and nothing new to download.
//
// - The triangle cladding on the podium's front was flat colour on a flat wall. Each triangle now rises
//   to a low point in its middle, as folded metal panels do, so the sun and the sky's reflection pick out
//   every facet.
// - The roof court's surfaces were plain colours. The paving becomes the photographed concrete slabs of the
//   pavements round the site; the rubber play surfaces get their granules, the planting beds grass and soil,
//   the wood its grain, the pavilion's weathering steel its rust and the planter kerbs their concrete. Those
//   are drawn in world metres in the shaders, so no texture coordinates are needed, and the fine grain fades
//   out where it would be smaller than a pixel, so it never shimmers.

import {
  BufferAttribute,
  BufferGeometry,
  LoadingManager,
  Mesh,
  MeshStandardMaterial,
  RepeatWrapping,
  SRGBColorSpace,
  TextureLoader,
  Vector3,
  type Object3D,
  type Texture,
} from 'three';

const NOISE = /* glsl */ `
  varying vec3 vPodPos;
  float podHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float podNoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(podHash(i), podHash(i + vec2(1.0, 0.0)), u.x), mix(podHash(i + vec2(0.0, 1.0)), podHash(i + vec2(1.0, 1.0)), u.x), u.y);
  }
  // how much of a pattern of cells "per" to the metre survives at this pixel's size: 1 sharp, 0 averaged away
  float podKeep(float per) { return 1.0 - smoothstep(0.35, 1.0, length(fwidth(vPodPos)) * per); }
`;

/** Adds GLSL `body` (changes diffuseColor.rgb, may set `podRough`; vPodPos is the world position). */
function shade(material: MeshStandardMaterial, key: string, body: string, uniforms: Record<string, { value: unknown }> = {}) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    const decl = Object.keys(uniforms).map((u) => `uniform sampler2D ${u};`).join('\n');
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vPodPos;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvPodPos = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${NOISE}\n${decl}\nfloat podRough = -1.0;`)
      .replace('#include <color_fragment>', `#include <color_fragment>\n${body}`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nif (podRough >= 0.0) roughnessFactor = podRough;');
  };
  material.customProgramCacheKey = () => key;
  material.needsUpdate = true;
}

/** Each triangle of the cladding becomes a low three-sided pyramid, 6 to 22 cm high, its own height each. */
function foldTriangles(mesh: Mesh) {
  const flat = mesh.geometry.index ? mesh.geometry.toNonIndexed() : mesh.geometry;
  const p = flat.getAttribute('position');
  const n = flat.getAttribute('normal');
  const out: number[] = [];
  const a = new Vector3(), b = new Vector3(), c = new Vector3(), up = new Vector3(), apex = new Vector3();
  for (let t = 0; t < p.count; t += 3) {
    a.fromBufferAttribute(p, t);
    b.fromBufferAttribute(p, t + 1);
    c.fromBufferAttribute(p, t + 2);
    up.fromBufferAttribute(n, t).normalize();
    apex.copy(a).add(b).add(c).divideScalar(3);
    const size = Math.sqrt(a.distanceTo(b) * b.distanceTo(c) + 1e-6);
    const k = Math.abs(Math.sin(apex.x * 12.9898 + apex.y * 78.233 + apex.z * 37.719) * 43758.5453) % 1;
    apex.addScaledVector(up, Math.min(0.22, size * (0.06 + 0.1 * k)));
    for (const [q, r] of [[a, b], [b, c], [c, a]]) out.push(q.x, q.y, q.z, r.x, r.y, r.z, apex.x, apex.y, apex.z);
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(out), 3));
  g.computeVertexNormals(); // unindexed, so each facet keeps its own normal
  mesh.geometry = g;
}

let paveMaps: { color: Texture; normal: Texture } | null = null;
function pave() {
  if (!paveMaps) {
    const load = (name: string) => {
      // its own loading manager: this runs while the model renders (BuildingScene's useMemo), and a loader on
      // three's default manager would update drei's loading bar (useProgress) mid-render, which React refuses
      const t = new TextureLoader(new LoadingManager()).load(`/textures/pavement/floor-tiles-09-${name}.webp`);
      t.wrapS = t.wrapT = RepeatWrapping;
      t.anisotropy = 8;
      return t;
    };
    paveMaps = { color: load('color'), normal: load('normal') };
    paveMaps.color.colorSpace = SRGBColorSpace;
  }
  return paveMaps;
}

/** The paving: the site's own photographed concrete slabs (as on the pavements round it), laid square to
 *  the plan at 2 m to a tile of the photograph, in place of the deck's drawn grid of small tiles. */
function layPaving(mesh: Mesh, m: MeshStandardMaterial) {
  const g = mesh.geometry;
  if (!g.userData.paved) {
    g.userData.paved = true;
    const p = g.getAttribute('position');
    const uv = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i++) {
      uv[2 * i] = p.getX(i) / 2;
      uv[2 * i + 1] = p.getZ(i) / 2;
    }
    g.setAttribute('uv', new BufferAttribute(uv, 2));
  }
  if (m.userData.paved) return;
  m.userData.paved = true;
  const maps = pave();
  m.map = maps.color;
  m.normalMap = maps.normal;
  m.normalScale.set(0.8, 0.8);
  m.color.set('#ffffff').multiplyScalar(1.35); // the photograph is a little dark for a sunlit roof
  m.roughness = 0.92;
  m.metalness = 0;
  m.needsUpdate = true;
}

/** GLSL per roof-court material. */
const COURT: Record<string, string> = {
  // poured rubber (EPDM): granules of about 1 cm, a few black and pale flecks, worn patches
  rubber: /* glsl */ `
    vec2 cell = floor(vPodPos.xz * 90.0);
    float keep = podKeep(90.0);
    float g = podHash(cell);
    vec3 c = diffuseColor.rgb * mix(1.0, mix(0.8, 1.12, g), keep);
    c = mix(c, vec3(0.03), step(0.94, podHash(cell + 7.3)) * keep * 0.8);
    c = mix(c, vec3(0.85), step(0.97, podHash(cell + 3.1)) * keep * 0.5);
    // poured in sections and walked on unevenly: mottled at a hand's breadth and at a few metres
    c *= (0.84 + 0.22 * podNoise(vPodPos.xz * 3.0)) * (0.9 + 0.14 * podNoise(vPodPos.xz * 0.6));
    // real EPDM is duller than paint
    float l = dot(c, vec3(0.299, 0.587, 0.114));
    diffuseColor.rgb = mix(vec3(l), c, 0.8) * 0.9;
    podRough = 0.95;
  `,
  // planting beds: grass with clumps, some dry blades, and soil showing through
  grass: /* glsl */ `
    float clump = podNoise(vPodPos.xz * 1.6) * 0.6 + podNoise(vPodPos.xz * 5.0) * 0.4;
    float keep = podKeep(40.0);
    float blade = mix(0.5, podHash(floor(vPodPos.xz * 40.0)), keep);
    vec3 green = mix(vec3(0.07, 0.15, 0.035), vec3(0.16, 0.26, 0.07), clump);
    green = mix(green, vec3(0.3, 0.28, 0.12), smoothstep(0.75, 0.95, blade) * 0.6);
    vec3 soil = vec3(0.09, 0.065, 0.045);
    diffuseColor.rgb = mix(green * (0.85 + 0.3 * blade), soil, smoothstep(0.62, 0.8, podNoise(vPodPos.xz * 0.9 + 4.0)) * 0.7);
    podRough = 1.0;
  `,
  // weathering steel: rust in patches, darker streaks running down, a few brighter orange spots
  corten: /* glsl */ `
    float rust = podNoise(vPodPos.xz * 1.5 + vPodPos.y * 0.7) * 0.6 + podNoise(vPodPos.xz * 6.0 - vPodPos.y * 2.0) * 0.4;
    float streak = podNoise(vec2((vPodPos.x + vPodPos.z) * 9.0, vPodPos.y * 0.8));
    diffuseColor.rgb *= mix(vec3(0.7, 0.62, 0.58), vec3(1.15, 1.0, 0.85), rust) * (0.85 + 0.2 * streak);
    podRough = 0.8;
  `,
  // wood: grain running along the planks (the longer horizontal axis is unknown, so both, faded by noise)
  wood: /* glsl */ `
    float keep = podKeep(12.0);
    float ring = sin((vPodPos.x + vPodPos.z) * 9.0 + podNoise(vPodPos.xz * vec2(0.6, 6.0)) * 7.0 + vPodPos.y * 4.0);
    diffuseColor.rgb *= mix(1.0, 0.86 + 0.16 * ring, keep) * (0.9 + 0.15 * podNoise(vPodPos.xz * 3.0 + vPodPos.y));
    podRough = 0.75;
  `,
  // planter kerbs: precast concrete, slightly mottled, darker near the ground where water splashes
  concrete: /* glsl */ `
    float keep = podKeep(30.0);
    diffuseColor.rgb *= (0.9 + 0.1 * podNoise(vPodPos.xz * 2.0 + vPodPos.y)) * mix(1.0, 0.94 + 0.08 * podHash(floor(vPodPos.xz * 30.0)), keep);
    podRough = 0.85;
  `,
};

const KINDS: Record<string, keyof typeof COURT> = {
  RG_Rubber_Blue: 'rubber',
  RG_Rubber_LightBlue: 'rubber',
  RG_Rubber_Terracotta: 'rubber',
  RG_Planting_Ground: 'grass',
  RG_Corten: 'corten',
  RG_Wood: 'wood',
  RG_Planter_Curb: 'concrete',
};

/** The roof court's surfaces only (also used by the podium's floor view, PodiumScene's RoofGarden). */
export function dressRoofCourt(root: Object3D) {
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh || Array.isArray(mesh.material)) return;
    const m = mesh.material as MeshStandardMaterial;
    if (m.name === 'RG_Deck_Tiles' || m.name === 'Pavers') return layPaving(mesh, m);
    const kind = KINDS[m.name];
    if (!kind || m.userData.podiumDressed) return;
    m.userData.podiumDressed = true;
    shade(m, `podium-${kind}`, COURT[kind]);
  });
}

/** The podium in the complex model: folded cladding and the roof court. */
export function dressPodium(scene: Object3D) {
  const folds: Mesh[] = [];
  scene.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh || Array.isArray(mesh.material)) return;
    const m = mesh.material as MeshStandardMaterial;
    if (!m.name.startsWith('A Tri')) return;
    folds.push(mesh);
    // folded aluminium: a little rougher than a mirror, so each facet shows a soft highlight
    m.roughness = 0.38;
    m.metalness = 0.7;
  });
  for (const mesh of folds) if (!mesh.userData.folded) {
    mesh.userData.folded = true;
    foldTriangles(mesh);
  }
  dressRoofCourt(scene);
}
