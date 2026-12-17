// Android biometric login -- fingerprint/face, opt-in, off by default.
//
// Two layers, not one:
// 1. isBiometricLockEnabled()/the on-off flag -- a plain, non-secret
//    device setting (which screen to show on cold start), same as any
//    other UI preference.
// 2. The session token itself. While the feature is OFF, it lives in
//    plain localStorage the same as it always has (see
//    api/serverConfig.ts) -- ordinary "stay logged in" behavior. Turning
//    it ON moves that SAME token into an Android Keystore-backed entry
//    (via this plugin's setData/getSecureData, accessControl
//    BIOMETRY_CURRENT_SET) that only decrypts behind a live
//    BiometricPrompt check, and removes the plain copy -- so a rooted
//    device or a plain file/backup read of app storage can no longer
//    recover a live session token without a real fingerprint/face
//    check. No fingerprint/face data itself is ever touched by this
//    app; the OS/Keystore owns that entirely.
//
// BIOMETRY_CURRENT_SET (not the plugin's more lenient BIOMETRY_ANY) is
// deliberate: the brief this shipped for explicitly wants "if device
// biometric enrollment changes, require normal password authentication
// again" -- which is exactly what BIOMETRY_CURRENT_SET gives for free
// at the OS level (enrolling a new fingerprint invalidates the Keystore
// key outright), rather than something this module has to detect and
// enforce itself.
import { Capacitor } from "@capacitor/core";
import { AccessControl, BiometricAuthError, NativeBiometric } from "@capgo/capacitor-native-biometric";
import { APP_NAME } from "../branding";
import { clearPlainStoredAuthToken, getAuthToken, readPlainStoredAuthToken, setAuthToken, setInMemoryAuthToken } from "../api/serverConfig";

const ENABLED_KEY = "pk_biometric_lock_enabled";
// A stable, app-specific key for the one secret this module ever stores
// -- the live session token, nothing else (never a password, never
// anything biometric).
const SECURE_DATA_KEY = "pk_secure_session_token";

export function isNativeAndroid(): boolean {
  return Capacitor.isNativePlatform() && Capacitor.getPlatform() === "android";
}

export function isBiometricLockEnabled(): boolean {
  if (!isNativeAndroid()) return false;
  try {
    return localStorage.getItem(ENABLED_KEY) === "1";
  } catch {
    return false;
  }
}

function setBiometricLockEnabledFlag(enabled: boolean): void {
  try {
    if (enabled) localStorage.setItem(ENABLED_KEY, "1");
    else localStorage.removeItem(ENABLED_KEY);
  } catch {
    /* storage unavailable -- the toggle just won't persist, not fatal */
  }
}

// Hardware + enrollment check -- distinct from isBiometricLockEnabled
// (the user's own on/off choice): a device with no fingerprint/face
// enrolled reports false here. Settings uses this to decide whether to
// even show the toggle.
export async function isBiometricSupported(): Promise<boolean> {
  if (!isNativeAndroid()) return false;
  try {
    const result = await NativeBiometric.isAvailable();
    return result.isAvailable;
  } catch {
    return false;
  }
}

function classifyFailure(err: any): "unavailable" | "cancelled" {
  const code = err?.code;
  if (
    code === BiometricAuthError.BIOMETRICS_UNAVAILABLE ||
    code === BiometricAuthError.BIOMETRICS_NOT_ENROLLED ||
    code === BiometricAuthError.PASSCODE_NOT_SET
  ) {
    return "unavailable";
  }
  return "cancelled";
}

export type EnableOutcome = "enabled" | "cancelled" | "unavailable" | "no_session";

// Settings' own "Enable Biometric Login" toggle calls this. The user is
// already logged in via the normal username/password flow (Phase 5.B's
// own required order) -- that's exactly what guarantees a real token is
// sitting in plain storage right now for this to move. setData's own
// native call is what shows the BiometricPrompt here; a success IS the
// "complete Android biometric verification" step, not a separate check
// before it.
export async function enableBiometricLogin(): Promise<EnableOutcome> {
  if (!isNativeAndroid()) return "unavailable";
  const token = readPlainStoredAuthToken();
  if (!token) return "no_session";
  try {
    await NativeBiometric.setData({
      key: SECURE_DATA_KEY,
      value: token,
      accessControl: AccessControl.BIOMETRY_CURRENT_SET,
      title: `Protect ${APP_NAME} login`,
      negativeButtonText: "Cancel",
      maxAttempts: 5,
    });
  } catch (err: any) {
    return classifyFailure(err);
  }
  clearPlainStoredAuthToken();
  setInMemoryAuthToken(token);
  setBiometricLockEnabledFlag(true);
  return "enabled";
}

// Logout, and the lock screen's own "use password instead", both route
// through this -- wipes the Keystore-backed entry (if any), turns the
// setting back off, and either restores the live token to plain storage
// (still logged in, just with the feature off -- e.g. Settings' own
// "turn it off" path, which must never accidentally sign the user out)
// or drops it entirely (logout already cleared it before calling this,
// so there's nothing left to restore). Never needs a biometric check
// itself -- deleting a Keystore entry doesn't require decrypting it.
export async function disableBiometricLogin(): Promise<void> {
  const stillLiveToken = getAuthToken();
  setBiometricLockEnabledFlag(false);
  if (stillLiveToken) {
    setAuthToken(stillLiveToken);
  } else {
    setInMemoryAuthToken(null);
  }
  if (!isNativeAndroid()) return;
  try {
    await NativeBiometric.deleteData({ key: SECURE_DATA_KEY });
  } catch {
    /* nothing stored, or already gone -- fine for a teardown */
  }
}

export type UnlockOutcome = "success" | "cancelled" | "unavailable" | "invalidated";

// The lock screen's own unlock attempt on cold start. getSecureData's
// native call is what shows the BiometricPrompt; on success the
// decrypted token goes straight into serverConfig's in-memory slot (see
// that module's own comment on why never back into plain storage), so
// every subsequent api/client.ts request this session just works, same
// as any other login -- this never bypasses the backend's own auth/
// business-membership checks, it only recovers the same token a normal
// login would have produced.
//
// NO_PROTECTED_CREDENTIALS_FOUND specifically means the Keystore key is
// gone or was invalidated (enrollment changed, app reinstalled, entry
// deleted) -- there is no "fail open" for that any more now that the
// token genuinely lives nowhere else; this turns the setting back off
// too, so Settings doesn't keep showing a toggle that can never unlock
// again.
export async function unlockWithBiometrics(reason: string): Promise<UnlockOutcome> {
  if (!isNativeAndroid()) return "unavailable";
  try {
    const { value } = await NativeBiometric.getSecureData({
      key: SECURE_DATA_KEY,
      reason,
      title: `Unlock ${APP_NAME}`,
      subtitle: reason,
      negativeButtonText: "Use password instead",
      maxAttempts: 5,
    });
    setInMemoryAuthToken(value);
    return "success";
  } catch (err: any) {
    if (err?.code === BiometricAuthError.NO_PROTECTED_CREDENTIALS_FOUND) {
      setBiometricLockEnabledFlag(false);
      return "invalidated";
    }
    return classifyFailure(err);
  }
}
