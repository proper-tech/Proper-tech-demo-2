'use client';

import { useLoader } from '@react-three/fiber';
import { useMemo } from 'react';
import { MultiplyBlending, SRGBColorSpace, TextureLoader } from 'three';

/** The baked shade's square: 600 m, centred 10 m east of the site's middle, as baked (scripts in README). */
const SIZE = 600;
const CENTRE: [number, number, number] = [10, 0.2, 0];
const URL = '/textures/ao/ground-ao.webp';
const noRaycast = () => {};

/**
 * The soft shade buildings cast on the ground round them whatever the sun does (ambient occlusion), baked in
 * Blender Cycles from the city, the street model and the complex onto a 600 m square and laid over the streets,
 * pavements and ground 20 cm up, multiplying what is under it: white leaves it as it is, the shade darkens it.
 * Without it the blocks stand on the ground like cut-outs; with it they sit in it, as in a rendered picture. Its
 * edges fade to white, so it ends unseen. Not raycast, so clicks and the street-level walk go through it.
 */
export function GroundShade() {
  const map = useLoader(TextureLoader, URL);
  const material = useMemo(() => {
    map.colorSpace = SRGBColorSpace;
    map.anisotropy = 8;
    return { map, transparent: true, premultipliedAlpha: true, blending: MultiplyBlending, depthWrite: false, toneMapped: false, fog: false };
  }, [map]);
  return (
    <mesh position={CENTRE} rotation-x={-Math.PI / 2} renderOrder={1} raycast={noRaycast}>
      <planeGeometry args={[SIZE, SIZE]} />
      <meshBasicMaterial {...material} />
    </mesh>
  );
}
