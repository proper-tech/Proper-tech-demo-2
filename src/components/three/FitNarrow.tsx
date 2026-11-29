'use client';

import { useEffect } from 'react';
import { useThree } from '@react-three/fiber';
import type { PerspectiveCamera } from 'three';

/**
 * Steps an orbit view back on a narrow (phone) screen so the whole model fits across, as the tower floors
 * already do (FloorScene's FitCamera). A view is framed for a wide stage; on a phone the stage is taller
 * than it is wide and the model was cut off at both sides.
 *
 * `fits` is the narrowest width / height the view from `position` still fits in: below it the camera moves
 * away from `target` in proportion. `drop` lowers the picture by that share of the stage's height on a
 * narrow screen, where the page's heading lies over the top of the stage.
 *
 * The view is set again only when the step changes (a turned phone), not on every resize: a phone's address
 * bar sliding away changes the height a little, and that must not undo the visitor's own turn or zoom.
 */
export function FitNarrow({ position, target, fits, drop = 0 }: { position: [number, number, number]; target: [number, number, number]; fits: number; drop?: number }) {
  const camera = useThree((s) => s.camera) as PerspectiveCamera;
  const controls = useThree((s) => s.controls) as { update?: () => void } | null;
  const width = useThree((s) => s.size.width);
  const height = useThree((s) => s.size.height);
  const k = Math.round(Math.max(1, fits / (width / height)) * 10) / 10;
  const [px, py, pz] = position;
  const [tx, ty, tz] = target;
  useEffect(() => {
    camera.position.set(tx + (px - tx) * k, ty + (py - ty) * k, tz + (pz - tz) * k);
    camera.lookAt(tx, ty, tz);
    controls?.update?.();
  }, [camera, controls, k, px, py, pz, tx, ty, tz]);
  // the picture's own shift follows every resize: it is given in pixels of the stage
  useEffect(() => {
    if (k > 1 && drop) camera.setViewOffset(width, height, 0, -height * drop, width, height);
    else camera.clearViewOffset();
    camera.updateProjectionMatrix();
    return () => camera.clearViewOffset();
  }, [camera, k, drop, width, height]);
  return null;
}
