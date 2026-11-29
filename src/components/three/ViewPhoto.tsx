'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef, useState } from 'react';
import { BackSide, LinearFilter, Matrix3, Matrix4, type Mesh, Quaternion, ShaderMaterial, SphereGeometry, SRGBColorSpace, type Texture, TextureLoader, Vector3 } from 'three';

/** A photograph of the 3D view from one camera: where it stood, which way it looked, and its lens. */
export type ViewShot = {
  url: string;
  position: Vector3;
  quaternion: Quaternion;
  /** vertical field of view (degrees) and width / height of the picture */
  fov: number;
  aspect: number;
};

/**
 * A photograph of the 3D view laid over it while the camera stands where the photograph was taken.
 *
 * The picture is the scene rendered from that camera, a little wider than any screen needs, and repainted as a
 * photograph, so every edge lies where the 3D one does. It is drawn on a sphere round the camera: each direction
 * is projected through the photograph's own camera, so it fits whatever the screen's shape or the camera's lens,
 * as long as the camera stands still on the spot. It fades in once the camera is there and `show` holds, and out
 * as soon as either stops, so turning, pointing at a floor or zooming hands straight back to the 3D.
 */
export function ViewPhoto({ shot, show }: { shot: ViewShot; show: boolean }) {
  const camera = useThree((s) => s.camera);
  const mesh = useRef<Mesh>(null);
  const [tex, setTex] = useState<Texture | null>(null);
  const opacity = useRef(0);

  useEffect(() => {
    let live = true;
    new TextureLoader().loadAsync(shot.url).then(
      (t) => {
        t.colorSpace = SRGBColorSpace;
        t.generateMipmaps = false;
        t.minFilter = LinearFilter;
        if (live) setTex(t);
      },
      () => undefined, // no photograph: the 3D view stays
    );
    return () => {
      live = false;
    };
  }, [shot.url]);

  const geometry = useMemo(() => new SphereGeometry(10, 48, 24), []);
  const material = useMemo(() => {
    // world directions into the photograph's camera space
    const toShot = new Matrix3().setFromMatrix4(new Matrix4().makeRotationFromQuaternion(shot.quaternion)).transpose();
    return new ShaderMaterial({
      uniforms: {
        map: { value: null },
        toShot: { value: toShot },
        tanHalf: { value: Math.tan((shot.fov * Math.PI) / 360) },
        aspect: { value: shot.aspect },
        opacity: { value: 0 },
      },
      vertexShader: /* glsl */ `
        varying vec3 vDir;
        void main() {
          vDir = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D map;
        uniform mat3 toShot;
        uniform float tanHalf;
        uniform float aspect;
        uniform float opacity;
        varying vec3 vDir;
        void main() {
          vec3 v = toShot * normalize(vDir);
          if (v.z > -0.01) discard;
          vec2 ndc = vec2(v.x / (-v.z * tanHalf * aspect), v.y / (-v.z * tanHalf));
          vec2 uv = 0.5 + 0.5 * ndc;
          // the photograph's own edge eases out over 1.5% of it, should a screen ever reach past it
          vec2 e = smoothstep(0.0, 0.015, uv) * smoothstep(0.0, 0.015, 1.0 - uv);
          gl_FragColor = vec4(texture2D(map, clamp(uv, 0.0, 1.0)).rgb, opacity * e.x * e.y);
          #include <colorspace_fragment>
        }`,
      side: BackSide,
      transparent: true,
      depthTest: false,
      depthWrite: false,
      toneMapped: false,
      fog: false,
    });
  }, [shot]);

  useEffect(() => () => {
    geometry.dispose();
    material.dispose();
  }, [geometry, material]);

  const forward = useMemo(() => new Vector3(), []);
  const shotForward = useMemo(() => new Vector3(0, 0, -1).applyQuaternion(shot.quaternion), [shot]);

  useFrame((_, dt) => {
    const m = mesh.current;
    if (!m) return;
    camera.getWorldDirection(forward);
    const here = !!tex && show && camera.position.distanceTo(shot.position) < 0.5 && forward.dot(shotForward) > 0.99995;
    opacity.current = here ? Math.min(1, opacity.current + dt / 0.8) : Math.max(0, opacity.current - dt / 0.2);
    m.visible = opacity.current > 0;
    if (!m.visible) return;
    m.position.copy(camera.position);
    material.uniforms.map.value = tex;
    material.uniforms.opacity.value = opacity.current * opacity.current * (3 - 2 * opacity.current);
  });

  // over the scene's own surfaces; never hit by pointer rays, so the floors underneath still answer
  return <mesh ref={mesh} name="WalkUi" geometry={geometry} material={material} renderOrder={5} frustumCulled={false} visible={false} raycast={() => null} />;
}
