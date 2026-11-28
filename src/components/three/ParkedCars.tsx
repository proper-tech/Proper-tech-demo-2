'use client';

// Parked cars in the open lots across the main road from the site. The drone's photographs show that ground
// paved and full of cars; left empty it read as a strange bare field. The car is a lighter copy of the street
// model's own (public/models/blocks/parked-car.glb, about a third of its triangles), drawn as one instanced
// mesh per part, so the whole car park costs a handful of draw calls. Where the cars stand
// (src/data/parkedCars.json: [u, v, heading, colour]) was laid out once, in rows wherever the city model's
// buildings and streets leave room: it follows the open ground, not real parking bays.

import { useMemo } from 'react';
import { useGLTF } from '@react-three/drei';
import { Color, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, Object3D, Quaternion, Vector3 } from 'three';
import spots from '@/data/parkedCars.json';

const CAR_URL = '/models/blocks/parked-car.glb';
const DRACO_URL = '/draco/';

/** The street model's paints (linear colours): white twice, as on Ulaanbaatar's streets. */
const PAINTS = [
  [0.88, 0.885, 0.89],
  [0.88, 0.885, 0.89],
  [0.5, 0.52, 0.54],
  [0.045, 0.05, 0.055],
  [0.008, 0.009, 0.011],
  [0.8, 0.8, 0.78],
].map(([r, g, b]) => new Color(r, g, b));

const noRaycast = () => {};

export function ParkedCars() {
  const { scene } = useGLTF(CAR_URL, DRACO_URL);
  const group = useMemo(() => {
    const out = new Object3D();
    const place = new Matrix4();
    const turn = new Quaternion();
    const up = new Vector3(0, 1, 0);
    const one = new Vector3(1, 1, 1);
    const at = new Vector3();
    scene.updateMatrixWorld(true);
    scene.traverse((o) => {
      const part = o as Mesh;
      if (!part.isMesh) return;
      const paint = (part.material as MeshStandardMaterial).name.includes('Paint');
      let material = part.material as MeshStandardMaterial;
      if (paint) {
        // the colour comes per car; the material's own is the multiplier, so white
        material = material.clone();
        material.color.set('#ffffff');
        material.metalness = 0.2;
        material.roughness = 0.35;
      }
      const cars = new InstancedMesh(part.geometry, material, spots.length);
      spots.forEach(([u, v, heading, colour], i) => {
        // the car's length is along its own x; the rows have it along the plan's v (three's -z)
        turn.setFromAxisAngle(up, heading + Math.PI / 2);
        place.compose(at.set(u, 0.02, -v), turn, one).multiply(part.matrixWorld);
        cars.setMatrixAt(i, place);
        if (paint) cars.setColorAt(i, PAINTS[colour % PAINTS.length]);
      });
      cars.castShadow = true;
      cars.receiveShadow = true;
      cars.raycast = noRaycast; // never in the way of a click, the walk or the camera's clearance checks
      cars.computeBoundingSphere();
      out.add(cars);
    });
    return out;
  }, [scene]);
  return <primitive object={group} />;
}
