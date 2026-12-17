import { useEffect, useState } from "react";
import { disableBiometricLogin, unlockWithBiometrics } from "../lib/biometricLock";
import { useAuth } from "../auth/AuthContext";
import { APP_NAME } from "../branding";

// Shown once per cold start of the Android app, before any page, when
// the shop has turned on "Enable Biometric Login" in Settings. Unlike
// before this screen protected secure storage, the live session token
// now genuinely lives nowhere except an Android Keystore-backed entry
// (see lib/biometricLock.ts) until this screen's own unlock succeeds --
// so there is no "fail open" path any more: a broken/changed/removed
// fingerprint falls back to the normal password login, never straight
// into the app.
export function BiometricLockScreen({ onUnlocked }: { onUnlocked: () => void }) {
  const { logout } = useAuth();
  const [status, setStatus] = useState<"prompting" | "failed" | "unavailable">("prompting");
  const [message, setMessage] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);

  async function attempt() {
    setStatus("prompting");
    setMessage(null);
    const outcome = await unlockWithBiometrics(`Unlock to open ${APP_NAME}`);
    if (outcome === "success") {
      onUnlocked();
    } else if (outcome === "unavailable" || outcome === "invalidated") {
      // disableBiometricLogin() also wipes the now-unreachable Keystore
      // entry -- without this, Settings would keep showing the toggle
      // as "on" even though it can never unlock again.
      await disableBiometricLogin();
      setStatus("unavailable");
      setMessage(
        outcome === "invalidated"
          ? "Your phone's fingerprint/face setup changed since this was turned on -- sign in with your password to continue."
          : "Fingerprint/face unlock isn't available right now -- sign in with your password to continue."
      );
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
      className="pk-fullscreen-center"
      style={{
        flexDirection: "column",
        gap: 18,
        textAlign: "center",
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
          : status === "unavailable"
          ? message
          : "That didn't go through. Try again, or sign in with your password instead."}
      </div>
      {status !== "unavailable" && (
        <button className="pk-btn" type="button" onClick={attempt}>
          Try again
        </button>
      )}
      <button className="pk-btn secondary" type="button" onClick={usePasswordInstead} disabled={loggingOut}>
        {loggingOut ? "..." : "Use password instead"}
      </button>
    </div>
  );
}
