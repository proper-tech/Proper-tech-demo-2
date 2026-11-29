// Life for the planting, in the shaders of the materials the models already have:
//
// - Leaves (the street trees' and shrubs' Tree_Leaves_Real, the roof court's RG_Leaves) move a little in the
//   wind: more the higher up the crown, each plant on its own phase, nothing at the trunk. Under
//   prefers-reduced-motion they stand still.
// - Each tree and shrub gets its own shade of green (some fresher, some darker or yellower), and its crown is a
//   little darker underneath and inside, so a row of the same model no longer looks stamped out.
// - The street model's lawns (Env Lawn) get clumps and a few dry patches over their texture.
//
// All of it is keyed on the plant's own position (its model matrix), so it needs no extra data in the models.

import { useFrame } from '@react-three/fiber';
import type { Material, MeshStandardMaterial, Object3D } from 'three';

const wind = { value: 0 };
let still = false;
if (typeof window !== 'undefined') still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Advances the wind; mount once in each view that shows planting. */
export function useWind() {
  useFrame((_, dt) => {
    if (!still) wind.value += Math.min(dt, 0.1);
  });
}

const LEAVES = /^(Tree_Leaves_Real|RG_Leaves)(\.\d{3})?$/;
const LAWN = /^Env Lawn(\.\d{3})?$/;

function leaves(m: MeshStandardMaterial, sway: number) {
  m.onBeforeCompile = (shader) => {
    shader.uniforms.uWind = wind;
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
uniform float uWind;
varying float vPlantTint;
varying float vPlantDepth;`,
      )
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
// the plant's own place: its phase in the wind and its shade of green
vec2 plantAt = modelMatrix[3].xz;
float plantSeed = fract(sin(dot(plantAt, vec2(12.9898, 78.233))) * 43758.5453);
vPlantTint = plantSeed;
// higher up the crown moves more; the trunk and the ground not at all
float plantUp = max(0.0, position.y - 0.4);
vPlantDepth = clamp(position.y / 6.0, 0.0, 1.0);
float gust = sin(uWind * 1.3 + plantSeed * 6.28) * 0.6 + sin(uWind * 2.9 + position.x * 0.7 + plantSeed * 3.0) * 0.4;
transformed.x += gust * ${sway.toFixed(4)} * plantUp;
transformed.z += cos(uWind * 1.1 + plantSeed * 4.0) * ${(sway * 0.6).toFixed(4)} * plantUp;`,
      );
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
varying float vPlantTint;
varying float vPlantDepth;`,
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
// some fresher, some darker, a few yellower; darker low in the crown, where less light gets in
vec3 plantShade = vPlantTint < 0.33 ? vec3(0.92, 1.04, 0.9) : vPlantTint < 0.66 ? vec3(0.82, 0.9, 0.84) : vec3(1.04, 1.0, 0.82);
diffuseColor.rgb *= plantShade * mix(0.78, 1.06, vPlantDepth);`,
      );
  };
  m.customProgramCacheKey = () => `plant-${sway}`;
  m.needsUpdate = true;
}

function lawn(m: MeshStandardMaterial) {
  m.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vLawnAt;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvLawnAt = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vLawnAt;
float lawnHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float lawnNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(lawnHash(i), lawnHash(i + vec2(1.0, 0.0)), u.x), mix(lawnHash(i + vec2(0.0, 1.0)), lawnHash(i + vec2(1.0, 1.0)), u.x), u.y);
}`,
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
// clumps a metre or two across, and dry patches where the lawn is walked on or gets little water
float lawnClump = lawnNoise(vLawnAt.xz * 0.9) * 0.6 + lawnNoise(vLawnAt.xz * 3.1) * 0.4;
float lawnDry = smoothstep(0.66, 0.86, lawnNoise(vLawnAt.xz * 0.25 + 7.0));
diffuseColor.rgb *= mix(0.84, 1.1, lawnClump);
diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1.25, 1.1, 0.7), lawnDry * 0.6);`,
      );
  };
  m.customProgramCacheKey = () => 'lawn';
  m.needsUpdate = true;
}

/** Dresses a loaded model's leaves and lawns (once per material: the models are cached). */
export function dressVegetation(root: Object3D) {
  const done = new Set<Material>();
  root.traverse((o) => {
    const mesh = o as { isMesh?: boolean; material?: Material | Material[] };
    if (!mesh.isMesh || !mesh.material) return;
    for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      if (done.has(m) || m.userData.vegetation) continue;
      done.add(m);
      if (LEAVES.test(m.name)) {
        m.userData.vegetation = true;
        // the roof court's shrubs are knee to chest high: they move less than a street tree's crown
        leaves(m as MeshStandardMaterial, m.name.startsWith('RG_') ? 0.012 : 0.006);
      } else if (LAWN.test(m.name)) {
        m.userData.vegetation = true;
        lawn(m as MeshStandardMaterial);
      }
    }
  });
}
