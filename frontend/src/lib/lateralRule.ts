// Mirrors backend/app/services/lateral_rule.py -- below 2ha either lateral
// size is allowed; at 2ha or above, 16mm is the only option. The backend
// enforces this too (the real authority), this is just so the UI disables
// 12mm and auto-switches before a round trip, instead of silently
// accepting a pick the save would correct anyway.
export const LARGE_AREA_THRESHOLD_HA = 2.0;

// Matches backend's own DEFAULT_16MM_LATERAL -- the real catalog has no
// bare "16mm" product, only specific variants (40/50/60cm), so the
// auto-correction has to land on one that actually exists.
export const DEFAULT_16MM_LATERAL = "16mm X 4 X 40cm";

export function enforceLateralSize(areaHa: number | null, lateralSize: string | null): string | null {
  if (areaHa != null && areaHa >= LARGE_AREA_THRESHOLD_HA && lateralSize?.startsWith("12mm")) {
    return DEFAULT_16MM_LATERAL;
  }
  return lateralSize;
}
