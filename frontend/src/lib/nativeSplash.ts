import { Capacitor } from "@capacitor/core";

// capacitor.config.ts points the whole WebView at the live Render URL
// (see that file's own comment) rather than loading a bundled local
// index.html, so the very first thing that happens on launch is the
// WebView navigating to that remote page -- no app JS of ours runs until
// that navigation finishes. The free Render plan this backend runs on
// spins down after ~15 minutes idle, so that first navigation can take
// 30-60s while it wakes back up; by default Capacitor's native splash
// auto-hides on its own short timer (~500ms, see launchShowDuration),
// long before that navigation completes, leaving nothing on screen but
// Render's own blank in-flight page for the rest of the wait (confirmed
// reported as "showing the render page").
//
// capacitor.config.ts sets launchAutoHide: false to stop that timer, so
// the native splash (now the app's own water-droplet mark, not
// Capacitor's default logo -- see android/.../res/drawable*/splash.png)
// stays up until this function explicitly hides it. Since this module
// only ever runs once the remote page's own JS bundle has loaded and
// executed, calling it right after the app's first paint is already as
// late as the slow Render wake-up could possibly make it -- there is
// nothing further to wait on.
export function hideNativeSplashAfterFirstPaint(): void {
  if (!Capacitor.isNativePlatform()) return;
  // Two rAFs (not one) -- the first fires before the browser has
  // necessarily painted this frame, the second is guaranteed to run only
  // after it has, so the splash never drops a frame early onto an
  // unstyled/blank flash of the real page underneath.
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      import("@capacitor/splash-screen")
        .then(({ SplashScreen }) => SplashScreen.hide())
        .catch(() => {
          // Never worth leaving the shop staring at a splash screen
          // forever over a plugin that failed to load.
        });
    });
  });
}
