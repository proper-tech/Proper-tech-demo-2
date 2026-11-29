import { LoadingManager, RepeatWrapping, SRGBColorSpace, TextureLoader, type MeshStandardMaterial, type Texture } from 'three';

/**
 * Photographed surfaces for the street model's roads, pavements and kerbs (all Poly Haven, CC0), in place of its
 * small stand-in textures, so the ground round the complex reads as real streets rather than grey fills:
 *  - roads and car parks: "Aerial Asphalt 01", a real road shot from above, 30 m square, with tar-sealed cracks,
 *    tyre marks and stains; one tile covers a long stretch, so it doesn't visibly repeat from the 3D view's height;
 *  - pavements: "Floor Tiles 09", the 50 cm ribbed concrete slabs of Ulaanbaatar's own pavements, 2 m a tile;
 *  - kerbs: "Gravel Concrete 03", the street model's own kerb texture at twice the size.
 * Each has colour and relief; all are matt (roughness 0.95), since the photographs' own roughness made the roads
 * catch the sky and turn blue. About 2.2 MB in all, loaded with the street. If one fails to load the street
 * model's own texture stays.
 */
type Surface = { dir: string; /** metres one tile of the photograph covers, 0 to keep the model's mapping */ tile: number; /** metres per UV unit on the model */ uv: number };
const SURFACES: Record<string, Surface> = {
  'Env Street Asphalt': { dir: '/textures/asphalt/aerial-asphalt-01', tile: 30, uv: 1 / 0.2476 },
  'Env Asphalt': { dir: '/textures/asphalt/aerial-asphalt-01', tile: 30, uv: 1 / 0.2476 },
  'Env Sidewalk': { dir: '/textures/pavement/floor-tiles-09', tile: 2, uv: 1 / 0.5556 },
  'Env Kerb': { dir: '/textures/pavement/gravel-concrete-03', tile: 0, uv: 1 },
};

// its own loading manager: dressStreet runs while the city renders, and a loader on three's default manager would
// update drei's loading bar (useProgress) mid-render, which React refuses ("Cannot update a component while rendering")
const loader = new TextureLoader(new LoadingManager());
const cache = new Map<string, Promise<Texture>>();
function texture(url: string, repeat: number, colour: boolean, anisotropy: number) {
  const key = `${url}|${repeat}`;
  if (!cache.has(key))
    cache.set(
      key,
      loader.loadAsync(url).then((t) => {
        t.wrapS = t.wrapT = RepeatWrapping;
        t.repeat.set(repeat, repeat);
        t.anisotropy = anisotropy;
        if (colour) t.colorSpace = SRGBColorSpace;
        return t;
      }),
    );
  return cache.get(key)!;
}

/** Puts the photographed surface on a street model material once its pictures are in. */
export function dressStreet(m: MeshStandardMaterial, name: string, anisotropy: number) {
  const s = SURFACES[name];
  if (!s || m.userData.streetPhoto) return;
  m.userData.streetPhoto = true;
  // the model's own textures keep their repeat when the photograph is laid the same way (the kerbs)
  const repeat = s.tile ? s.uv / s.tile : (m.map?.repeat.x ?? 1);
  Promise.all([
    texture(`${s.dir}-color.webp`, repeat, true, anisotropy),
    texture(`${s.dir}-normal.webp`, repeat, false, anisotropy),
  ])
    .then(([color, normal]) => {
      m.map = color;
      m.normalMap = normal;
      m.normalScale.set(0.8, 0.8);
      m.roughness = 0.95;
      m.metalness = 0;
      m.color.set('#ffffff');
      m.needsUpdate = true;
    })
    .catch(() => {
      // the street model's own texture stays
    });
}
