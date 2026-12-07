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

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
