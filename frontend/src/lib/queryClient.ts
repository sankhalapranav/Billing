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
