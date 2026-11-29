/**
 * Facts about the complex for the project information page (app/[locale]/info), copied from the architect's
 * schematic design sheets: the massing sheet with the architect's notes, the capacity table
 * (ХҮЧИН ЧАДЛЫН МЭДЭЭЛЭЛ), the landscaping schedule (ТОХИЖИЛТЫН ТҮҮВЭР) and the planting schedule
 * (НОГООН БАЙГУУЛАМЖ ТҮҮВЭР). The apartment, block and parking totals are in building.ts (capacity).
 *
 * Where the notes and the capacity table disagree (parking per block, the number of outdoor spaces), only
 * the table's figures are used.
 */

/** Each block's footprint in metres and its storeys above ground, from the architect's notes. */
export const blocks = [
  { id: 'A', size: '28.8 × 20.4', storeys: 3 },
  { id: 'B', size: '21.6 × 21.0', storeys: 16 },
  { id: 'C', size: '21.6 × 21.0', storeys: 16 },
  { id: 'D', size: '18.0 × 30.0', storeys: 3 },
] as const;

/** The one-storey basement under the complex: two parts, in metres. */
export const basementSize = '36.0 × 55.2 + 18.0 × 30.0';

/** Capacity table rows not already in building.ts. */
export const ramps = { car: 5, carArea: 135.33, accessible: 7 };
export const accessibleParking = { heated: 3, outdoor: 2 };

/** Landscaping schedule: hard surfaces and equipment. */
export const landscaping = {
  footpaths: 620.4, // m²
  roads: 1135.3, // m², roads and parking
  lampPosts: 13, // with solar panels
  rubberSurface: 110, // m²
  playEquipment: 3, // sets
  exerciseEquipment: 8,
};

/** Planting schedule. */
export const planting = {
  hedge: 200, // running metres
  conifers: 24, // Siberian pine, pine and the like
  spruces: 68,
  lawn: 730, // m², 20% of the site
};

/** Mongolian building norms (БНбД) the design follows. */
export const norms = ['БНбД 30-01-04', 'БНбД 31-03-03', 'БНбД II-66-88', 'БНбД 21-02-02', 'БНбД 31-01-10'];
