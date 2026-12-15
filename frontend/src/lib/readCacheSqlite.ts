// The native-Android read-cache backend (brief §4.1 -- a real on-device
// SQLite file, not just the browser's own IndexedDB every other
// platform uses; see readCache.ts for the switch and its IndexedDB
// fallback if this fails to initialise). Built on @capacitor-community/
// sqlite, whose own CapacitorSQLite plugin only does anything on a real
// native build -- this file is never reached on web/desktop at all (see
// readCache.ts's platform check), and its one real device/native-build
// test is still owed (this sandbox can `npx cap sync android` and
// confirm the plugin registers, but can't run an actual Android
// emulator or device to prove the schema/queries work end to end).
import { CapacitorSQLite, SQLiteConnection, type SQLiteDBConnection } from "@capacitor-community/sqlite";

const DB_NAME = "pk_read_cache";
const DB_VERSION = 1;

let connectionPromise: Promise<SQLiteDBConnection> | null = null;

async function getConnection(): Promise<SQLiteDBConnection> {
  if (!connectionPromise) {
    connectionPromise = (async () => {
      const sqlite = new SQLiteConnection(CapacitorSQLite);
      const isConn = await sqlite.isConnection(DB_NAME, false);
      const db = isConn.result
        ? await sqlite.retrieveConnection(DB_NAME, false)
        : await sqlite.createConnection(DB_NAME, false, "no-encryption", DB_VERSION, false);
      await db.open();
      await db.execute(
        "CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, body TEXT NOT NULL, saved_at TEXT NOT NULL)"
      );
      return db;
    })();
  }
  return connectionPromise;
}

// Throws (never swallows) on any failure -- readCache.ts's own
// initialisation probe is what decides to fall back to IndexedDB; once
// that probe has passed, a later failure here is a real error worth
// surfacing rather than silently losing a write.
export async function probe(): Promise<void> {
  await getConnection();
}

export async function put(key: string, body: unknown): Promise<void> {
  const db = await getConnection();
  await db.run("INSERT OR REPLACE INTO responses (key, body, saved_at) VALUES (?, ?, ?)", [
    key,
    JSON.stringify(body),
    new Date().toISOString(),
  ]);
}

export async function get(key: string): Promise<unknown | undefined> {
  const db = await getConnection();
  const result = await db.query("SELECT body FROM responses WHERE key = ?", [key]);
  const row = result.values?.[0] as { body?: string } | undefined;
  if (!row?.body) return undefined;
  try {
    return JSON.parse(row.body);
  } catch {
    return undefined;
  }
}

export async function pruneOlderThan(cutoffIso: string): Promise<void> {
  const db = await getConnection();
  await db.run("DELETE FROM responses WHERE saved_at < ?", [cutoffIso]);
}
