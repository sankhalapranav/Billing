import { useEffect, useState } from "react";
import { getAllEntries, subscribeOutbox, type OutboxEntry } from "./offlineOutbox";

// Live view of the offline outbox for the Sync Status screen and the
// small "pending sync" badges elsewhere -- re-reads whenever any part of
// the app enqueues, updates or clears an entry (offlineOutbox.ts's own
// notify()), so a page never has to poll it by hand.
export function useOutbox(): OutboxEntry[] {
  const [entries, setEntries] = useState<OutboxEntry[]>([]);

  useEffect(() => {
    let cancelled = false;
    const load = () => {
      getAllEntries().then((rows) => {
        if (!cancelled) setEntries(rows);
      });
    };
    load();
    const unsubscribe = subscribeOutbox(load);
    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, []);

  return entries;
}

export function usePendingSyncCount(): number {
  const entries = useOutbox();
  return entries.filter((e) => e.status === "pending" || e.status === "syncing" || e.status === "failed").length;
}
