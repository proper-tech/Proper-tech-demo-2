// Landmarks and streets round the site, named in the 3D view when the surroundings are shown (FloorPicker).
// The first three places, and their distances by road, are the owner's (location-film/scene.py). The others are
// placed from Wikipedia (the museum, Gandan, the department store), Wikimedia Commons (the arts university) and
// OpenStreetMap (Metro Mall), with their distances in a straight line from the site. The streets and the
// points their names sit on are from OpenStreetMap (location-film/roads.json, map data © OpenStreetMap
// contributors), each about 170 m from the site or at its nearest point when further.

export type LandmarkId =
  | 'roundabout'
  | 'square'
  | 'embassy'
  | 'suis'
  | 'metroMall'
  | 'museum'
  | 'gandan'
  | 'deptStore'
  | 'ikhToiruu'
  | 'bumtsend'
  | 'damba'
  | 'sukhbaatar'
  | 'bagaToiruu'
  | 'ikhSurguuli';

export interface Landmark {
  id: LandmarkId;
  /** A place (named with a pin and its distance) or a street (its name on the ground). */
  kind: 'place' | 'street';
  /** Latitude, longitude. */
  at: [number, number];
  /** Distance from the site in km (places only): by road where `byRoad`, otherwise in a straight line. */
  km?: number;
  byRoad?: boolean;
}

export const LANDMARKS: Landmark[] = [
  { id: 'roundabout', kind: 'place', at: [47.92834, 106.90522], km: 0.6, byRoad: true },
  { id: 'square', kind: 'place', at: [47.9189, 106.9176], km: 1.5, byRoad: true },
  { id: 'embassy', kind: 'place', at: [47.92336, 106.92423], km: 1.6, byRoad: true },
  { id: 'suis', kind: 'place', at: [47.926222, 106.914028], km: 0.4 },
  { id: 'metroMall', kind: 'place', at: [47.92653, 106.91526], km: 0.4 },
  { id: 'museum', kind: 'place', at: [47.9208, 106.9154], km: 0.9 },
  { id: 'gandan', kind: 'place', at: [47.92306, 106.895], km: 1.3 },
  { id: 'deptStore', kind: 'place', at: [47.91703, 106.90625], km: 1.3 },
  { id: 'ikhToiruu', kind: 'street', at: [47.928577, 106.912164] },
  { id: 'bumtsend', kind: 'street', at: [47.926648, 106.910758] },
  { id: 'damba', kind: 'street', at: [47.925473, 106.909032] },
  { id: 'sukhbaatar', kind: 'street', at: [47.928415, 106.914344] },
  { id: 'bagaToiruu', kind: 'street', at: [47.925984, 106.914783] },
  { id: 'ikhSurguuli', kind: 'street', at: [47.928695, 106.917262] },
];
