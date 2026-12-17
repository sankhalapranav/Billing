import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { api } from "../api/client";
import { getActiveBusinessId, setActiveBusinessId } from "../api/serverConfig";
import { clearAllCachedQueryData } from "../lib/queryClient";
import { useAuth } from "../auth/AuthContext";
import type { MyBusiness } from "../api/types";

type BusinessState = {
  businesses: MyBusiness[];
  activeBusiness: MyBusiness | null;
  loading: boolean;
  switchBusiness: (businessId: number) => void;
  refresh: () => Promise<void>;
};

const BusinessContext = createContext<BusinessState | null>(null);

export function BusinessProvider({ children }: { children: ReactNode }) {
  const { user, loading: authLoading } = useAuth();
  const [businesses, setBusinesses] = useState<MyBusiness[]>([]);
  const [activeBusiness, setActiveBusinessState] = useState<MyBusiness | null>(null);
  const [loading, setLoading] = useState(true);

  // A generation counter, not a boolean "cancelled" flag, because two
  // overlapping refreshes can both still be in flight at once (e.g.
  // React StrictMode's dev-only double-invoke of this effect, or a
  // fast reload racing a slightly slower one already under way) --
  // only the result of whichever call started MOST RECENTLY is ever
  // allowed to commit, so an older, slower response can't land after a
  // newer one and clobber it back to stale (or empty) data.
  const refreshGeneration = useRef(0);

  const refresh = useCallback(async () => {
    const generation = ++refreshGeneration.current;
    const stillCurrent = () => generation === refreshGeneration.current;

    if (!user) {
      if (stillCurrent()) {
        setBusinesses([]);
        setActiveBusinessState(null);
        setLoading(false);
      }
      return;
    }
    setLoading(true);
    try {
      const mine = await api.get<MyBusiness[]>("/api/businesses/mine");
      if (!stillCurrent()) return;
      setBusinesses(mine);
      const storedId = getActiveBusinessId();
      // If the stored id is one this account no longer belongs to (a
      // stale value from a previous account on a shared device, or a
      // membership that was since removed), fall back to the account's
      // own first business -- same order (oldest membership first) the
      // backend's own get_active_business falls back to when no header
      // is sent at all, so the two never disagree.
      const resolved = mine.find((b) => b.id === storedId) ?? mine[0] ?? null;
      setActiveBusinessId(resolved?.id ?? null);
      setActiveBusinessState(resolved);
    } catch {
      if (stillCurrent()) {
        setBusinesses([]);
        setActiveBusinessState(null);
      }
    } finally {
      if (stillCurrent()) setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    // Holds off until AuthContext has actually finished its own check,
    // not just until `user` looks falsy -- on every fresh page load
    // `user` starts out null for a moment before the real session check
    // resolves, and treating that as "this account has zero
    // businesses" would, just for that one render, send an already-
    // registered account's whole app shell into a bogus redirect to
    // /register-business before the real check even ran (this is
    // exactly what happened before this guard was added: landing on
    // the dashboard right after registering a business, then bouncing
    // straight back to the registration form).
    if (authLoading) return;
    refresh();
  }, [authLoading, refresh]);

  function switchBusiness(businessId: number) {
    setActiveBusinessId(businessId);
    // Every page's own cached query (farmers, invoices, stock, ...) is
    // keyed with no business id in it at all -- switching which business
    // is active must drop every one of those caches, not just the page
    // currently open, or a page not revisited yet would go on showing
    // the OLD business's data the moment it's next opened. A full reload
    // is the simplest way to guarantee that cleanly, matching how
    // AuthContext's own logout() already clears the query cache before
    // the next login.
    //
    // clearAllCachedQueryData() (not a bare queryClient.clear()) matters
    // here specifically: PersistQueryClientProvider only flushes a
    // cleared cache back to its own localStorage key on its own
    // debounced schedule, and the window.location.href reload below
    // doesn't wait for that -- without also wiping the storage key
    // synchronously, the reloaded page could rehydrate the OLD
    // business's still-persisted cache before a single fresh request is
    // ever made.
    clearAllCachedQueryData();
    window.location.href = "/";
  }

  return (
    <BusinessContext.Provider value={{ businesses, activeBusiness, loading, switchBusiness, refresh }}>
      {children}
    </BusinessContext.Provider>
  );
}

export function useBusiness(): BusinessState {
  const ctx = useContext(BusinessContext);
  if (!ctx) throw new Error("useBusiness must be used within BusinessProvider");
  return ctx;
}

// Gates the main app behind "this account belongs to at least one
// business" -- true for every pre-existing account (the startup backfill
// gave them one) and for anyone added as staff, but NOT for a brand new
// self-registered account (POST /api/auth/register never creates a
// business membership -- see its own docstring), which lands here with
// zero businesses and needs to register its own before anything
// business-scoped (every page except this one) will even load.
export function RequireBusiness({ children }: { children: ReactNode }) {
  const { loading, activeBusiness } = useBusiness();
  if (loading) return null;
  if (!activeBusiness) return <Navigate to="/register-business" replace />;
  return <>{children}</>;
}
