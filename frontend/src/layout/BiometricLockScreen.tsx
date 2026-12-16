import { useEffect, useState } from "react";
import { verifyBiometric } from "../lib/biometricLock";
import { useAuth } from "../auth/AuthContext";
import { APP_NAME } from "../branding";

// Shown once per cold start of the Android app, before any page, when
// the shop has turned on "Unlock with fingerprint" in Settings -- the
// account session underneath is untouched either way (see
// lib/biometricLock.ts's own header comment); this only blocks the UI
// until the prompt succeeds.
export function BiometricLockScreen({ onUnlocked }: { onUnlocked: () => void }) {
  const { logout } = useAuth();
  const [status, setStatus] = useState<"prompting" | "failed">("prompting");
  const [loggingOut, setLoggingOut] = useState(false);

  async function attempt() {
    setStatus("prompting");
    const outcome = await verifyBiometric(`Unlock to open ${APP_NAME}`);
    if (outcome === "success") {
      onUnlocked();
    } else if (outcome === "unavailable") {
      // The device no longer has a usable fingerprint/face set up (removed
      // since this was turned on, or never really available) -- never trap
      // someone out of their own data over that, just let them straight in.
      onUnlocked();
    } else {
      setStatus("failed");
    }
  }

  useEffect(() => {
    attempt();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function usePasswordInstead() {
    setLoggingOut(true);
    await logout();
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 18,
        padding: 24,
        textAlign: "center",
        background: "var(--pk-bg, #f4f5f7)",
      }}
    >
      <div
        style={{
          width: 64,
          height: 64,
          borderRadius: "50%",
          background: "var(--pk-teal-light)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 30,
        }}
        aria-hidden="true"
      >
        🔒
      </div>
      <div style={{ fontWeight: 700, fontSize: 16 }}>{APP_NAME} is locked</div>
      <div style={{ color: "var(--pk-text-muted)", fontSize: 13, maxWidth: 280 }}>
        {status === "prompting"
          ? "Waiting for your fingerprint or face…"
          : "That didn't go through. Try again, or sign in with your password instead."}
      </div>
      <button className="pk-btn" type="button" onClick={attempt}>
        Try again
      </button>
      <button className="pk-btn secondary" type="button" onClick={usePasswordInstead} disabled={loggingOut}>
        {loggingOut ? "..." : "Use password instead"}
      </button>
    </div>
  );
}
