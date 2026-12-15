// The local write queue behind full offline support: a write made with
// no connection is stored here (IndexedDB, so it survives a reload or
// the app being closed) instead of failing, and replayed against the
// real server once one comes back (see syncEngine.ts). Only api/client.ts
// and syncEngine.ts should import this module directly -- a page never
// touches the outbox itself, it just calls api.post/api.put as always.
//
// Local placeholder ids: a record created offline gets a negative
// integer id (real server ids are always positive), so existing code
// that does `const f = await api.post(...); use(f.id)` keeps working
// unchanged -- it just gets a placeholder to chain further offline
// creates against (e.g. a scheme file's farmer_id) until everything
// syncs and every reference to that placeholder is swapped for the real
// id the server actually assigned (see resolveLocalIds below).

const DB_NAME = "pk_offline";
const DB_VERSION = 1;
const OUTBOX_STORE = "outbox";
const META_STORE = "meta";
const ID_MAP_STORE = "localIdMap";

export type OutboxStatus = "pending" | "syncing" | "synced" | "conflict" | "failed";

export interface OutboxEntry {
  seq: number; // auto-assigned, defines replay order (always creation order)
  method: "POST" | "PUT";
  path: string;
  body: unknown;
  localId?: number; // set only when this entry's own request is a create
  label: string;
  idempotencyKey: string;
  status: OutboxStatus;
  createdAt: string;
  syncedAt?: string;
  error?: string;
  conflictCurrent?: unknown;
  // Which business was active when this write was MADE, not whichever
  // one happens to be active when it's later replayed -- syncEngine.ts
  // sends this as the request's own X-Business-Id header. Without it,
  // a write queued while Business A was active would silently be
  // replayed against whatever business the Business Switcher happened
  // to be on by the time a connection came back (the backend's
  // get_active_business falls back to the account's first membership
  // with no header at all), misattributing it to the wrong business
  // outright for anyone belonging to more than one. Null only for a
  // write made before any business was ever picked (practically never,
  // since every page that writes is already behind RequireBusiness).
  businessId: number | null;
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(OUTBOX_STORE)) {
        db.createObjectStore(OUTBOX_STORE, { keyPath: "seq", autoIncrement: true });
      }
      if (!db.objectStoreNames.contains(META_STORE)) {
        db.createObjectStore(META_STORE, { keyPath: "key" });
      }
      if (!db.objectStoreNames.contains(ID_MAP_STORE)) {
        db.createObjectStore(ID_MAP_STORE, { keyPath: "localId" });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function promisifyRequest<T>(req: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function withStore<T>(storeName: string, mode: IDBTransactionMode, fn: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await openDb();
  try {
    const tx = db.transaction(storeName, mode);
    const store = tx.objectStore(storeName);
    const result = await promisifyRequest(fn(store));
    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    return result;
  } finally {
    db.close();
  }
}

// Decrements forever, persisted, so a placeholder id is never reused
// across app reloads even once its own entry has synced and been
// removed -- a stale reference to a reused id could otherwise silently
// resolve to the wrong record.
async function nextLocalId(): Promise<number> {
  const db = await openDb();
  try {
    const tx = db.transaction(META_STORE, "readwrite");
    const store = tx.objectStore(META_STORE);
    const current = (await promisifyRequest(store.get("nextLocalId") as IDBRequest<{ key: string; value: number } | undefined>))?.value ?? -1;
    const next = current - 1;
    store.put({ key: "nextLocalId", value: next });
    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    return current;
  } finally {
    db.close();
  }
}

const listeners = new Set<() => void>();
function notify(): void {
  listeners.forEach((fn) => fn());
}

export function subscribeOutbox(fn: () => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export interface EnqueueInput {
  method: "POST" | "PUT";
  path: string;
  body: unknown;
  isCreate?: boolean;
  label: string;
  // Generated by the caller (api/client.ts) BEFORE its first real attempt,
  // not here -- that first attempt already carried this same key, so if
  // it actually reached the server before the connection dropped, the
  // eventual sync replay (reusing this key) is recognised as the same
  // write rather than double-applied. A fresh key here would only be
  // correct for a write that was never attempted at all.
  idempotencyKey: string;
  businessId: number | null;
}

export interface EnqueueResult {
  entry: OutboxEntry;
  localId?: number;
}

export async function enqueueWrite(input: EnqueueInput): Promise<EnqueueResult> {
  const localId = input.isCreate ? await nextLocalId() : undefined;
  const entry: Omit<OutboxEntry, "seq"> = {
    method: input.method,
    path: input.path,
    body: input.body,
    localId,
    label: input.label,
    idempotencyKey: input.idempotencyKey,
    status: "pending",
    createdAt: new Date().toISOString(),
    businessId: input.businessId,
  };
  const seq = await withStore<number>(OUTBOX_STORE, "readwrite", (store) => store.add(entry) as IDBRequest<number>);
  notify();
  return { entry: { ...entry, seq }, localId };
}

export async function getAllEntries(): Promise<OutboxEntry[]> {
  const all = await withStore<OutboxEntry[]>(OUTBOX_STORE, "readonly", (store) => store.getAll() as IDBRequest<OutboxEntry[]>);
  return all.sort((a, b) => a.seq - b.seq);
}

export async function getPendingEntries(): Promise<OutboxEntry[]> {
  const all = await getAllEntries();
  return all.filter((e) => e.status === "pending" || e.status === "failed");
}

export async function updateEntry(seq: number, patch: Partial<OutboxEntry>): Promise<void> {
  // One transaction, read then write -- NOT withStore (its promisifyRequest
  // would overwrite an onsuccess handler set up here before it ever fires,
  // which is exactly what silently dropped every status update this
  // function tried to make, so an entry stayed "pending" forever and got
  // resent on every later sync pass no matter how many times it actually
  // succeeded -- only this module's own idempotency key kept that from
  // creating a duplicate record each time).
  const db = await openDb();
  try {
    const tx = db.transaction(OUTBOX_STORE, "readwrite");
    const store = tx.objectStore(OUTBOX_STORE);
    const existing = await promisifyRequest(store.get(seq) as IDBRequest<OutboxEntry | undefined>);
    if (existing) store.put({ ...existing, ...patch });
    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
  notify();
}

export async function clearSyncedEntries(): Promise<void> {
  const all = await getAllEntries();
  const db = await openDb();
  try {
    const tx = db.transaction(OUTBOX_STORE, "readwrite");
    const store = tx.objectStore(OUTBOX_STORE);
    for (const e of all) {
      if (e.status === "synced") store.delete(e.seq);
    }
    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
  notify();
}

export async function setLocalIdMapping(localId: number, realId: number): Promise<void> {
  await withStore<IDBValidKey>(ID_MAP_STORE, "readwrite", (store) => store.put({ localId, realId }));
}

export async function getLocalIdMap(): Promise<Record<number, number>> {
  const rows = await withStore<{ localId: number; realId: number }[]>(ID_MAP_STORE, "readonly", (store) => store.getAll() as IDBRequest<{ localId: number; realId: number }[]>);
  const map: Record<number, number> = {};
  for (const r of rows) map[r.localId] = r.realId;
  return map;
}

// Recursively swaps any negative integer it finds (a local placeholder
// id) for its real server id, wherever the mapping has one -- a
// negative number with no mapping yet (its own create hasn't synced)
// is left exactly as it is; the caller (syncEngine) checks for that and
// defers the entry rather than sending a request that still has a fake
// id in it.
export function resolveLocalIds<T>(value: T, map: Record<number, number>): T {
  if (typeof value === "number" && Number.isInteger(value) && value < 0) {
    return (value in map ? map[value] : value) as unknown as T;
  }
  if (Array.isArray(value)) {
    return value.map((v) => resolveLocalIds(v, map)) as unknown as T;
  }
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      out[k] = resolveLocalIds(v, map);
    }
    return out as T;
  }
  return value;
}

// True if `value` still contains a negative integer with no entry in
// `map` -- the sync engine uses this to tell "still waiting on another
// queued create" apart from "fully resolved, safe to send".
export function hasUnresolvedLocalId(value: unknown, map: Record<number, number>): boolean {
  if (typeof value === "number" && Number.isInteger(value) && value < 0) {
    return !(value in map);
  }
  if (Array.isArray(value)) {
    return value.some((v) => hasUnresolvedLocalId(v, map));
  }
  if (value && typeof value === "object") {
    return Object.values(value as Record<string, unknown>).some((v) => hasUnresolvedLocalId(v, map));
  }
  return false;
}
