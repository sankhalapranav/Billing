// Mirrors backend/app/services/lateral_rule.py -- below 2ha either lateral
// size is allowed; at 2ha or above, 16mm is the only option. The backend
// enforces this too (the real authority), this is just so the UI disables
// 12mm and auto-switches before a round trip, instead of silently
// accepting a pick the save would correct anyway.
export const LARGE_AREA_THRESHOLD_HA = 2.0;

export function enforceLateralSize(areaHa: number | null, lateralSize: string | null): string | null {
  if (areaHa != null && areaHa >= LARGE_AREA_THRESHOLD_HA && lateralSize === "12mm") {
    return "16mm";
  }
  return lateralSize;
}
