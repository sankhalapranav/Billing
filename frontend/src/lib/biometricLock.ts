// A local re-entry lock for the Android app -- WhatsApp/banking-app
// style: the account session itself (the Bearer token already in
// localStorage, see api/serverConfig.ts) is untouched and keeps working
// exactly as it always has; this only gates whether the app's own UI is
// shown on a fresh launch, so someone who picks up an already-signed-in
// phone can't just open the app and see farmers/financial data without
// a fingerprint/face check first. Opt-in and off by default -- enabled
// from Settings, only ever offered where the hardware/OS actually
// supports it.
import { Capacitor } from "@capacitor/core";
import { NativeBiometric, BiometricAuthError } from "@capgo/capacitor-native-biometric";
import { APP_NAME } from "../branding";

const ENABLED_KEY = "pk_biometric_lock_enabled";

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

export function setBiometricLockEnabled(enabled: boolean): void {
  try {
    if (enabled) localStorage.setItem(ENABLED_KEY, "1");
    else localStorage.removeItem(ENABLED_KEY);
  } catch {
    /* storage unavailable -- the toggle just won't persist, not fatal */
  }
}

// Hardware + enrollment check -- distinct from isBiometricLockEnabled
// (the user's own on/off choice): a device with no fingerprint/face
// enrolled, or that's had it removed since the setting was turned on,
// reports false here. Settings uses this to decide whether to even show
// the toggle; the lock gate uses it to fail OPEN (never lock someone out
// of their own data over broken/removed biometric enrollment) rather
// than fail closed.
export async function isBiometricSupported(): Promise<boolean> {
  if (!isNativeAndroid()) return false;
  try {
    const result = await NativeBiometric.isAvailable();
    return result.isAvailable;
  } catch {
    return false;
  }
}

export type VerifyOutcome = "success" | "cancelled" | "unavailable";

// Shows the OS's own fingerprint/face prompt. Never throws -- every
// rejection (user cancelled, too many attempts, hardware removed
// mid-session, ...) resolves to a plain outcome the lock screen can act
// on, since none of those are actual errors in this app, just reasons
// to let the person retry or fall back to logging in with a password.
export async function verifyBiometric(reason: string): Promise<VerifyOutcome> {
  if (!isNativeAndroid()) return "unavailable";
  try {
    await NativeBiometric.verifyIdentity({
      reason,
      title: `Unlock ${APP_NAME}`,
      subtitle: reason,
      negativeButtonText: "Use password instead",
      maxAttempts: 5,
    });
    return "success";
  } catch (err: any) {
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
}
