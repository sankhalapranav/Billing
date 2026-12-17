import { QueryClient } from "@tanstack/react-query";

// gcTime long enough that persisted data (see App.tsx's
// PersistQueryClientProvider) actually survives being offline for a
// realistic stretch -- the default 5 minutes would garbage-collect it
// almost immediately, defeating the point of "you can still see your
// data with no connection".
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      gcTime: 1000 * 60 * 60 * 24,
    },
  },
});

// The localStorage key App.tsx's PersistQueryClientProvider persists
// this cache under -- shared here (not just a literal in App.tsx) so
// clearAllCachedQueryData below can wipe the same key.
export const QUERY_PERSIST_STORAGE_KEY = "pk-query-cache";

// Every query result (farmers, quotations, stock, ...) belongs to
// whichever account+business was active when it was fetched -- none of
// react-query's own cache keys carry an account or business id, so
// switching to a DIFFERENT one (a new login, a brand-new signup, not
// just a business switch within the same account -- see
// BusinessContext.tsx's own switchBusiness for that case) must never
// leave the previous account/business's data reachable, even for the
// single render before a fresh fetch would overwrite it.
//
// queryClient.clear() alone empties the in-memory cache, but
// PersistQueryClientProvider only flushes that emptied state back to
// localStorage on its own debounced schedule -- closing/reloading the
// app in that window would still rehydrate the stale persisted blob on
// next launch. Removing the storage key directly, synchronously, right
// here closes that race outright.
export function clearAllCachedQueryData(): void {
  queryClient.clear();
  try {
    window.localStorage.removeItem(QUERY_PERSIST_STORAGE_KEY);
  } catch {
    /* no-op -- private window / blocked storage, nothing persisted to clear anyway */
  }
}
