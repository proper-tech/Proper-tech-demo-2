/** The landmarks round the complex, as drawn in the location film (location-film/scene.py). [lon, lat]. */
export const landmarks = {
  // the middle of Sükhbaatar Square
  square: [106.9176, 47.9189] as [number, number],
  // Wikidata Q33309063, Zaluuchuudyn Örgön Chölöö 5 / Beijing Street 2
  embassy: [106.92423, 47.92336] as [number, number],
  // Bayanburd roundabout, by the Bayanburd shop and bus stop on Ikh Toiruu: "Чингэлтэйн тойрог" on
  // OpenStreetMap (ways 58269120, 1527901564)
  roundabout: [106.90522, 47.92834] as [number, number],
};
export type LandmarkId = keyof typeof landmarks;

/** Distances from the site in the location film and beside it, in km, as the owner gave them (by road).
 *  The routes drawn in the film (OSRM) come out a little different; see location-film/README.md. */
export const filmDistances: Record<LandmarkId, number> = { square: 1.5, roundabout: 0.6, embassy: 1.6 };
