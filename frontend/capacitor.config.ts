import type { CapacitorConfig } from '@capacitor/cli';

// server.url points the WebView straight at the live cloud backend
// instead of the bundled copy of dist/ under webDir -- the same "it's
// really just a browser pointed at the deployed app" model desktop_app.py
// already uses. The practical reason: webDir alone bundles a frozen
// snapshot of the frontend inside the APK, so every future UI change
// would need a brand new APK built and manually reinstalled before a shop
// ever saw it. Loading the live URL means the app always shows whatever
// is currently deployed, the moment it's deployed, with no reinstall.
// Trade-off, by design, not an oversight: a cold launch with literally no
// internet at that instant needs a connection to load the page at all
// (same as desktop) -- once loaded, the existing offline-view behavior
// (queryClient.ts's persisted cache + OfflineBanner) still covers a
// connection dropping mid-use.
const config: CapacitorConfig = {
  appId: 'com.pushkarirrigation.app',
  appName: 'Pushkar Irrigation',
  webDir: 'dist',
  server: {
    url: 'https://pushkar-irrigation-5cgv.onrender.com',
    cleartext: false
  }
};

export default config;
