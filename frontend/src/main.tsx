import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./i18n";
// Self-hosted (bundled by Vite, no runtime network request) rather than a
// Google Fonts <link> -- this app has to look right on a shop's PC with no
// internet connection. Marathi/Devanagari text isn't covered by Inter and
// keeps falling through to the OS's own Indic font (Nirmala UI on Windows),
// which already renders it well; only the Latin/numeral UI chrome gets the
// friendlier face.
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/inter/800.css";
import "./index.css";
import "leaflet/dist/leaflet.css";
import App from "./App.tsx";
import { hideNativeSplashAfterFirstPaint } from "./lib/nativeSplash";

// Narrow (phone, <=860px) screens default to the sidebar closed -- it's
// an off-canvas drawer there (see index.css's max-width: 860px block),
// not the always-visible desktop column, so it needs to start hidden
// rather than flashed open over the page on first load. Set
// synchronously, before React even renders, so there's no visible flash
// either way.
//
// Tablet widths (861-1024px) reuse the exact same "pk-sidebar-collapsed"
// class, but index.css only gives it the phone drawer/backdrop/bottom-nav
// meaning at <=860px -- above that it's still the desktop 68px icon rail,
// just defaulted to collapsed instead of expanded, matching the brief's
// "tablet: collapsible rail" layout without any new CSS of its own.
if (window.innerWidth <= 1024) {
  document.body.classList.add("pk-sidebar-collapsed");
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
hideNativeSplashAfterFirstPaint();
