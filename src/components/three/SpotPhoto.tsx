'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef, useState } from 'react';
import { BackSide, LinearFilter, type Mesh, ShaderMaterial, SphereGeometry, SRGBColorSpace, type Texture, TextureLoader, Vector3 } from 'three';

/** Loaded panoramas, kept so that walking back to a viewpoint shows its photograph at once. */
const cache = new Map<string, Promise<Texture>>();

function load(url: string) {
  let p = cache.get(url);
  if (!p) {
    p = new TextureLoader().loadAsync(url).then((t) => {
      t.colorSpace = SRGBColorSpace;
      // no mipmaps: they would draw a seam down the panorama's 360° join, and the picture is never minified much
      t.generateMipmaps = false;
      t.minFilter = LinearFilter;
      t.needsUpdate = true;
      return t;
    });
    cache.set(url, p);
  }
  return p;
}

/**
 * The photographic panorama of a viewpoint, laid over the 3D scene while you stand on the spot.
 *
 * The picture is an equirectangular panorama rendered from this scene at the viewpoint's eye and then repainted as
 * a photograph, so every edge lies where the 3D one does and the two can trade places. It is drawn on a sphere
 * that follows the camera, over everything but the walk arrows (which are drawn after it), and fades in once the
 * camera has arrived and out as soon as it moves off the spot. `yaw` is the direction, in the scene, of the
 * picture's centre (the viewpoint's first look), measured like the camera's heading: atan2(x, -z).
 */
export function SpotPhoto({ url, eye, yaw }: { url: string | null; eye: Vector3 | null; yaw: number }) {
  const camera = useThree((s) => s.camera);
  const mesh = useRef<Mesh>(null);
  const [tex, setTex] = useState<Texture | null>(null);
  const opacity = useRef(0);

  useEffect(() => {
    if (!url) return;
    let live = true;
    load(url).then(
      (t) => live && setTex(t),
      () => live && setTex(null), // no photograph: the 3D view stays
    );
    return () => {
      live = false;
    };
  }, [url]);

  const geometry = useMemo(() => new SphereGeometry(10, 64, 32), []);
  const material = useMemo(
    () =>
      new ShaderMaterial({
        uniforms: { map: { value: null }, yaw: { value: 0 }, opacity: { value: 0 } },
        vertexShader: /* glsl */ `
          varying vec3 vDir;
          void main() {
            vDir = position;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }`,
        fragmentShader: /* glsl */ `
          uniform sampler2D map;
          uniform float yaw;
          uniform float opacity;
          varying vec3 vDir;
          void main() {
            vec3 d = normalize(vDir);
            float lon = atan(d.x, -d.z) - yaw;
            float u = fract(lon / 6.28318531 + 0.5);
            float v = 0.5 + asin(clamp(d.y, -1.0, 1.0)) / 3.14159265;
            gl_FragColor = vec4(texture2D(map, vec2(u, v)).rgb, opacity);
            #include <colorspace_fragment>
          }`,
        side: BackSide,
        transparent: true,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
        fog: false,
      }),
    [],
  );

  useEffect(() => () => {
    geometry.dispose();
    material.dispose();
  }, [geometry, material]);

  useFrame((_, dt) => {
    const m = mesh.current;
    if (!m) return;
    // looking round, the camera circles its target 0.1 m away, so it strays up to 0.2 m from the eye; a step is
    // 3.4 m, so anything within 0.35 m is still standing on the spot
    const here = !!(tex && url && eye && camera.position.distanceTo(eye) < 0.35);
    // in quickly once there; out quicker still, so the 3D takes over as the step begins
    opacity.current = here ? Math.min(1, opacity.current + dt / 0.6) : Math.max(0, opacity.current - dt / 0.25);
    m.visible = opacity.current > 0;
    if (!m.visible) return;
    m.position.copy(camera.position);
    material.uniforms.map.value = tex;
    material.uniforms.yaw.value = yaw;
    material.uniforms.opacity.value = opacity.current * opacity.current * (3 - 2 * opacity.current);
  });

  if (!url) return null;
  // drawn after the scene's own transparent surfaces and before the walk arrows (10); never hit by the walk rays
  return <mesh ref={mesh} name="WalkUi" geometry={geometry} material={material} renderOrder={5} frustumCulled={false} visible={false} raycast={() => null} />;
}
