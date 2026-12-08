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
  },
  plugins: {
    // The free Render plan this backend runs on spins the service down
    // after ~15 minutes idle; the first request after that wakes it back
    // up, which can take 30-60s. Without this, Capacitor's own splash
    // auto-hides almost immediately and that whole wait plays out as a
    // blank/loading page served by Render itself underneath -- confirmed
    // reported as "showing the render page" (it shouldn't). Keeping the
    // branded native splash up (launchAutoHide: false) until
    // nativeBootstrap.ts's own health-check round-trip actually succeeds
    // means the shop only ever sees this app's own logo, never Render's.
    SplashScreen: {
      launchShowDuration: 0,
      launchAutoHide: false,
      backgroundColor: '#ffffffff',
      androidScaleType: 'CENTER_INSIDE'
    }
  }
};

export default config;
