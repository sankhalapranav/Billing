// Drains the offline outbox (offlineOutbox.ts) against the real server
// once there's a connection -- triggered on reconnect, periodically
// while online, and by the Sync Status screen's manual "Sync now".
import { getAuthToken, getServerBaseUrl } from "../api/serverConfig";
import { subscribeOfflineStatus, isOffline } from "./offlineStatus";
import { queryClient } from "./queryClient";
import {
  getPendingEntries,
  getLocalIdMap,
  setLocalIdMapping,
  updateEntry,
  resolveLocalIds,
  hasUnresolvedLocalId,
  subscribeOutbox,
  type OutboxEntry,
} from "./offlineOutbox";

const PERIODIC_SYNC_MS = 30_000;

let syncing = false;

// A path may carry a query string (api/client.ts's withExpectedUpdatedAt
// appends ?expected_updated_at=... to a queueOffline PUT) -- split it off
// before walking "/"-segments, or the last path segment (id, possibly
// still a negative placeholder) would have that query string glued onto
// it and never parse as a clean integer.
function splitQuery(path: string): [string, string] {
  const i = path.indexOf("?");
  return i === -1 ? [path, ""] : [path.slice(0, i), path.slice(i)];
}

function resolvePathLocalIds(path: string, map: Record<number, number>): string {
  const [base, query] = splitQuery(path);
  const resolvedBase = base
    .split("/")
    .map((segment) => {
      const n = Number(segment);
      if (Number.isInteger(n) && n < 0) {
        return String(n in map ? map[n] : n);
      }
      return segment;
    })
    .join("/");
  return resolvedBase + query;
}

function pathHasUnresolvedLocalId(path: string, map: Record<number, number>): boolean {
  const [base] = splitQuery(path);
  return base.split("/").some((segment) => {
    const n = Number(segment);
    return Number.isInteger(n) && n < 0 && !(n in map);
  });
}

interface SendResult {
  ok: boolean;
  status: number;
  body: any;
}

async function sendEntry(entry: OutboxEntry, map: Record<number, number>): Promise<SendResult> {
  const path = resolvePathLocalIds(entry.path, map);
  const body = resolveLocalIds(entry.body, map);
  const baseUrl = getServerBaseUrl();
  const token = getAuthToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "Idempotency-Key": entry.idempotencyKey,
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  // The business that was active when this write was MADE (see
  // OutboxEntry.businessId's own comment) -- never whatever happens to
  // be active now, which could be a different business entirely if the
  // Business Switcher was used while this entry sat queued.
  if (entry.businessId) headers["X-Business-Id"] = String(entry.businessId);

  let res: Response;
  try {
    res = await fetch(`${baseUrl}${path}`, {
      method: entry.method,
      credentials: "include",
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    return { ok: false, status: 0, body: null };
  }
  let parsed: any = null;
  try {
    parsed = await res.json();
  } catch {
    /* no/invalid JSON body (e.g. a 204) -- fine, parsed stays null */
  }
  return { ok: res.ok, status: res.status, body: parsed };
}

// One pass over every still-pending/failed entry, oldest first. Returns
// whether anything actually synced this pass -- runSync keeps calling
// this until a pass makes no progress, since an entry blocked on another
// entry's local id can become sendable the moment that other entry syncs
// earlier in the very same pass.
async function runOnePass(): Promise<boolean> {
  const entries = await getPendingEntries();
  if (entries.length === 0) return false;
  const map = await getLocalIdMap();
  let progressed = false;

  for (const entry of entries) {
    if (isOffline()) break; // lost the connection mid-drain -- stop, resume on the next trigger

    const blocked = pathHasUnresolvedLocalId(entry.path, map) || hasUnresolvedLocalId(entry.body, map);
    if (blocked) continue; // may resolve later in this same pass, or in a later one

    await updateEntry(entry.seq, { status: "syncing" });
    const result = await sendEntry(entry, map);

    if (result.ok) {
      if (entry.localId !== undefined && result.body && typeof result.body.id === "number") {
        await setLocalIdMapping(entry.localId, result.body.id);
        map[entry.localId] = result.body.id;
      }
      await updateEntry(entry.seq, { status: "synced", syncedAt: new Date().toISOString(), error: undefined });
      progressed = true;
    } else if (result.status === 409) {
      await updateEntry(entry.seq, {
        status: "conflict",
        conflictCurrent: result.body?.detail?.current ?? result.body?.detail ?? result.body,
        error: result.body?.detail?.message || "This record changed elsewhere.",
      });
    } else {
      const message =
        result.status === 0
          ? "Lost connection mid-sync -- will retry."
          : result.body?.detail || `Server returned ${result.status}.`;
      await updateEntry(entry.seq, { status: "failed", error: typeof message === "string" ? message : JSON.stringify(message) });
      if (result.status === 0) break; // a real network drop -- stop this pass, no point trying the rest right now
    }
  }
  return progressed;
}

export async function runSync(): Promise<void> {
  if (syncing || isOffline()) return;
  syncing = true;
  try {
    let madeProgress = true;
    let guard = 0;
    while (madeProgress && guard < 50) {
      madeProgress = await runOnePass();
      guard += 1;
    }
    // Broad invalidation on purpose: a sync can touch almost anything
    // (a farmer, a quotation, stock) and correctness matters far more
    // here than shaving a handful of refetches.
    await queryClient.invalidateQueries();
  } finally {
    syncing = false;
  }
}

let started = false;
export function startSyncEngine(): void {
  if (started) return;
  started = true;
  subscribeOfflineStatus((offline) => {
    if (!offline) void runSync();
  });
  subscribeOutbox(() => {
    if (!isOffline()) void runSync();
  });
  setInterval(() => {
    if (!isOffline()) void runSync();
  }, PERIODIC_SYNC_MS);
  if (!isOffline()) void runSync();
}
