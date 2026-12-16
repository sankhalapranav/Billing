// api.printUrl() may already have appended ?token=...&business_id=...
// (Android) or returned a bare path with no query string at all
// (desktop, single business) -- this picks the right separator either
// way instead of assuming one. Used to force a user/company photo
// <img> to actually re-fetch after an upload/removal, since the
// underlying URL never otherwise changes.
export function cacheBusted(url: string, v: number): string {
  return `${url}${url.includes("?") ? "&" : "?"}v=${v}`;
}
