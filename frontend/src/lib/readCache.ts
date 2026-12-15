// A durable, per-business local copy of every GET response this app has
// actually fetched (brief §4.1/§4.2 -- "view offline" across the whole
// app, not just the handful of screens offlineOutbox.ts's write-queue
// already covers). Deliberately keyed by the raw request path, not an
// entity model: api/client.ts writes through every successful GET and
// reads back from here on the one path that currently throws
// OfflineError, so every existing page's useQuery(() => api.get(path))
// gets this for free -- no page needed to change to pick it up.
//
// Platform-chosen backend, decided once at first use: a real on-device
// SQLite file on native Android (readCacheSqlite.ts, brief §4.1's own
// "use SQLite... or an appropriate platform-supported persistent
// database"), IndexedDB everywhere else (web, desktop's browser
// window, and Android's own webview as a fallback if the native plugin
// can't initialise for some reason -- a missing cache backend should
// never be a crash, just a quieter offline experience).
import { Capacitor } from "@capacitor/core";
import * as indexedDbBackend from "./readCacheIndexedDb";

interface Backend {
  put(key: string, body: unknown): Promise<void>;
  get(key: string): Promise<unknown | undefined>;
  pruneOlderThan(cutoffIso: string): Promise<void>;
}

let backendPromise: Promise<Backend> | null = null;

async function resolveBackend(): Promise<Backend> {
  if (Capacitor.getPlatform() === "android") {
    try {
      const sqlite = await import("./readCacheSqlite");
      await sqlite.probe();
      return sqlite;
    } catch (err) {
      // eslint-disable-next-line no-console
      console.warn("Native SQLite read-cache unavailable, falling back to IndexedDB.", err);
    }
  }
  return indexedDbBackend;
}

function getBackend(): Promise<Backend> {
  if (!backendPromise) backendPromise = resolveBackend();
  return backendPromise;
}

// businessId is part of the key, not a separate index, so a cache
// entry physically cannot leak across the business-switch boundary --
// reading business B's own key can never return a row written while
// business A was active, whatever bug might exist elsewhere.
function cacheKey(businessId: number | null, path: string): string {
  return `${businessId ?? "none"}:${path}`;
}

export async function cacheGetResponse(businessId: number | null, path: string, body: unknown): Promise<void> {
  try {
    const backend = await getBackend();
    await backend.put(cacheKey(businessId, path), body);
  } catch {
    // Best-effort: a quota error, private-browsing storage block, or a
    // native plugin hiccup must never take down the real response the
    // caller already has in hand.
  }
}

export async function getCachedResponse<T>(businessId: number | null, path: string): Promise<T | undefined> {
  try {
    const backend = await getBackend();
    return (await backend.get(cacheKey(businessId, path))) as T | undefined;
  } catch {
    return undefined;
  }
}

const PRUNE_MAX_AGE_DAYS = 30;
let pruned = false;

// Run once per app session (not on every write) -- cheap enough, and
// keeps a device that's gone a long time between visits from growing
// this cache forever.
export function pruneStaleEntriesOnce(): void {
  if (pruned) return;
  pruned = true;
  const cutoff = new Date(Date.now() - PRUNE_MAX_AGE_DAYS * 24 * 60 * 60 * 1000).toISOString();
  void getBackend()
    .then((backend) => backend.pruneOlderThan(cutoff))
    .catch(() => {
      /* best-effort housekeeping -- a failed prune just means the cache grows a little more than ideal */
    });
}
