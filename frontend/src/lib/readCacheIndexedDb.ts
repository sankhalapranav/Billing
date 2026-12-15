// The default local read-cache backend (web, desktop, and Android's own
// webview as a fallback -- see readCache.ts for when the native SQLite
// backend is used instead). A completely separate IndexedDB database
// from offlineOutbox.ts's `pk_offline` (write queue) on purpose: this
// one is disposable -- every row here is just a copy of something the
// server already has, safe to drop and re-fetch, never the source of
// truth the outbox is.

const DB_NAME = "pk_read_cache";
const DB_VERSION = 1;
const STORE = "responses";

export interface CacheRow {
  key: string;
  body: unknown;
  savedAt: string;
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE)) {
        db.createObjectStore(STORE, { keyPath: "key" });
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

export async function put(key: string, body: unknown): Promise<void> {
  const db = await openDb();
  try {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).put({ key, body, savedAt: new Date().toISOString() } satisfies CacheRow);
    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
}

export async function get(key: string): Promise<unknown | undefined> {
  const db = await openDb();
  try {
    const tx = db.transaction(STORE, "readonly");
    const row = await promisifyRequest(tx.objectStore(STORE).get(key) as IDBRequest<CacheRow | undefined>);
    return row?.body;
  } finally {
    db.close();
  }
}

export async function pruneOlderThan(cutoffIso: string): Promise<void> {
  const db = await openDb();
  try {
    const tx = db.transaction(STORE, "readwrite");
    const store = tx.objectStore(STORE);
    const all = await promisifyRequest(store.getAll() as IDBRequest<CacheRow[]>);
    for (const row of all) {
      if (row.savedAt < cutoffIso) store.delete(row.key);
    }
    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
}
