# The location film (`public/media/location-hook-1*.mp4`)

The home page's hook (`src/components/HookFilm.tsx`): 47 s, 1080 × 1920, from Ulaanbaatar down onto the site, the
towers rising out of the plot, the two main roads, a route to each landmark, and the complex at sunset.

It has two kinds of footage:

- **The map** (everything with lines, pins and words) is drawn by `render.py` over satellite imagery, so every
  outline, road, route, name and distance is real data, not a model's guess:
  - imagery: Esri World Imagery tiles (`tiles.py`, cached in `tiles/`). **Check Esri's terms before
    publishing commercially**, or swap in licensed imagery (Mapbox, or our own drone orthophoto).
  - the parcel and blocks: `src/data/site.json`, placed with the same fit as `src/lib/geo.ts` (`scene.py`).
  - routes: OSRM over OpenStreetMap (`route-*.json`); roads: OpenFreeMap (`roads.py`, `roads.json`);
    Ulaanbaatar's outline: Nominatim (`ub.geojson`).
  - distances on screen: the owner's figures (`scene.py`, `LANDMARKS`), by road. OSRM's routes come out at
    1.29 km (square), 0.95 km (roundabout) and 1.55 km (embassy); change the labels there if those are preferred.
  - the camera: keyframes in `camera.py` (seconds, zoom levels).
- **Two Higgsfield shots** (Seedance 2.5, 9:16, 1080p), cut in by `edit.py`:
  - A: first frame is the map's own frame at 19 s (`render.py`'s `clean()`), last frame the `aerial-back`
    render outpainted to 9:16; the towers rise from the plot as the camera tilts down onto them.
  - B: the sunset render (`hero-sunset`) outpainted to 9:16, a slow orbit, with the closing title.

To re-make it (Python 3, OpenCV, Pillow, mapbox-vector-tile, shapely, ffmpeg, the Inter fonts; `site.json` path at
the top of `scene.py`):

```bash
python3 render.py map-ub.mp4                       # the map film, about 8 minutes
python3 edit.py map-en.mp4 shotA.mp4 shotB.mp4 master.mp4   # a near-lossless master (crf 14)
# web copies (public/media/location-hook-2*): 1080 x 1920 at ~2.4 Mb/s, 720 x 1280 at ~1.3 Mb/s for the
# desktop frame, and a full-screen copy at ~8.5 Mb/s (crf 19), loaded only by "Watch full screen"
```

The words on the film are English on every language's page; a Mongolian or Chinese copy is a change of the
strings in `scene.py` and `render.py` (Chinese also needs a CJK font).

## The wide cut, for big screens

`ORIENT=landscape` makes the same film at 2560 × 1440 for screens over 52rem (`HookFilm.tsx` picks the cut):
its own camera keyframes (`KEYS_LAND` in `camera.py`), every size scaled by `K`, the closing list down the right.
The two Higgsfield shots were made again in 16:9 (shot A from the landscape map's frame at 19 s, ending on the
`aerial-back` render; shot B from the sunset render outpainted to 16:9).

```bash
ORIENT=landscape python3 render.py map-land.mp4      # about 45 minutes
ORIENT=landscape python3 edit.py map-land.mp4 shotA-land.mp4 shotB-land.mp4 master-land.mp4
# public/media/location-hook-3-1080.mp4 (1920 x 1080, ~4.5 Mb/s), -1440.mp4 (~7 Mb/s, high-density or very wide
# screens), -1440-hq.mp4 (crf 18, "Watch full screen"), -poster.jpg
```
