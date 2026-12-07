import { useOnlineStatus } from "../lib/useOnlineStatus";

// Shown app-wide the moment any request actually fails to reach the
// server (see api/client.ts's OfflineError) -- the honest version of
// "view offline, edit online": never silent about which mode you're in,
// since a save button that quietly does nothing is worse than one that
// explains why.
export function OfflineBanner() {
  const offline = useOnlineStatus();
  if (!offline) return null;
  return (
    <div
      style={{
        padding: "8px 20px",
        background: "var(--pk-warning-bg)",
        color: "var(--pk-warning-text)",
        fontSize: 12.5,
        fontWeight: 600,
        textAlign: "center",
      }}
    >
      You're offline -- showing your last saved data. Changes need an internet connection to save.
    </div>
  );
}
