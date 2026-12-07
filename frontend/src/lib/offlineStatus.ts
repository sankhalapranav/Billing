// Tracks real connectivity to THIS app's own backend, not just "does the
// device have a network interface" -- navigator.onLine famously says
// "online" the moment WiFi is connected even with no internet at all, or
// when the cloud backend itself is down but the WiFi is fine. api/client.ts
// reports the ground truth instead: every actual request outcome (a
// network-level failure vs. a response, even an error response, actually
// arriving) is what flips this.
const OFFLINE_EVENT = "pk:offline";
const ONLINE_EVENT = "pk:online";

let offline = false;
const listeners = new Set<(offline: boolean) => void>();

export function reportNetworkFailure(): void {
  if (!offline) {
    offline = true;
    window.dispatchEvent(new CustomEvent(OFFLINE_EVENT));
    listeners.forEach((fn) => fn(true));
  }
}

export function reportNetworkSuccess(): void {
  if (offline) {
    offline = false;
    window.dispatchEvent(new CustomEvent(ONLINE_EVENT));
    listeners.forEach((fn) => fn(false));
  }
}

export function isOffline(): boolean {
  return offline;
}

export function subscribeOfflineStatus(fn: (offline: boolean) => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
