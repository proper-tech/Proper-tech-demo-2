import { RepeatWrapping, SRGBColorSpace, TextureLoader, type MeshStandardMaterial, type Texture } from 'three';

/**
 * The roads' and car parks' surface: Poly Haven's "Aerial Asphalt 01" (CC0), a photograph of a real road from
 * above, 30 m square, with its tar-sealed cracks, tyre marks and stains. One tile covers a whole stretch of
 * street, so unlike the street model's own half-metre asphalt it doesn't repeat visibly from the 3D view's
 * height, and it reads as a road rather than a grey fill. Colour at 2048 px (about 7 px a metre), relief and
 * roughness at lower sizes; about 1.7 MB in all, loaded with the street.
 */
const DIR = '/textures/asphalt/aerial-asphalt-01';
/** Metres the photograph covers. */
const TILE = 30;
/** The street models' asphalt UVs (environment.glb, and city.glb's streets laid to match): one unit every 4.04 m. */
const UV_METRES = 1 / 0.2476;
const REPEAT = UV_METRES / TILE;

let maps: Promise<{ color: Texture; normal: Texture; rough: Texture }> | null = null;
function load() {
  if (!maps) {
    const loader = new TextureLoader();
    const get = (name: string, colour: boolean) =>
      loader.loadAsync(`${DIR}-${name}.webp`).then((t) => {
        t.wrapS = t.wrapT = RepeatWrapping;
        t.repeat.set(REPEAT, REPEAT);
        if (colour) t.colorSpace = SRGBColorSpace;
        return t;
      });
    maps = Promise.all([get('color', true), get('normal', false), get('rough', false)]).then(([color, normal, rough]) => ({ color, normal, rough }));
  }
  return maps;
}

/** Puts the photographic asphalt on a street model material ("Env Street Asphalt", "Env Asphalt") once it is in. */
export function dressAsphalt(m: MeshStandardMaterial, anisotropy: number) {
  if (m.userData.asphalt) return;
  m.userData.asphalt = true;
  load()
    .then(({ color, normal, rough }) => {
      for (const t of [color, normal, rough]) t.anisotropy = anisotropy;
      m.map = color;
      m.normalMap = normal;
      m.normalScale.set(0.8, 0.8);
      m.roughnessMap = rough;
      m.roughness = 1;
      m.color.set('#ffffff');
      m.needsUpdate = true;
    })
    .catch(() => {
      // the street model's own asphalt stays
    });
}
