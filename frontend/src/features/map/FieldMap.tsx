import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { MapContainer, Marker, Polygon, TileLayer, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import type { Corner } from "../../api/types";

// Leaflet's default marker icons reference image files Vite doesn't bundle
// by default; point them at the CDN copies rather than fighting the bundler.
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png",
  iconUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png",
  shadowUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png",
});

const CORNER_ORDER: { key: string; labelKey: string }[] = [
  { key: "NW", labelKey: "map.nw" },
  { key: "NE", labelKey: "map.ne" },
  { key: "SE", labelKey: "map.se" },
  { key: "SW", labelKey: "map.sw" },
];

const DEFAULT_CENTER: [number, number] = [19.9975, 76.0]; // Maharashtra centroid
const LOCATE_ZOOM = 18; // close enough to make out individual plots on satellite imagery
const MIN_CLICK_ZOOM = 15; // below this, a click can be tens/hundreds of metres off -- refuse it

function ClickCapture({
  onClick,
  onTooFarOut,
}: {
  onClick: (lat: number, lon: number) => void;
  onTooFarOut: () => void;
}) {
  const map = useMapEvents({
    click(e) {
      if (map.getZoom() < MIN_CLICK_ZOOM) {
        onTooFarOut();
        return;
      }
      onClick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

/** Recenters the live map whenever a new target is set -- e.g. right after
 * the operator types (or a search resolves) a corner's coordinates, so they
 * land on the actual plot and can click the remaining corners visually,
 * instead of having to find it by panning/zooming from the state-wide
 * default view. */
function FlyToTarget({ target }: { target: { lat: number; lon: number; nonce: number } | null }) {
  const map = useMap();
  useEffect(() => {
    if (target) {
      map.flyTo([target.lat, target.lon], Math.max(map.getZoom(), LOCATE_ZOOM));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target?.nonce]);
  return null;
}

// Approximate haversine distance in metres -- for the LIVE preview only.
// The authoritative area/length (Shapely + pyproj, geodesically correct)
// comes from the backend once corners are saved (services/geometry.py);
// this is just fast visual feedback while placing pins.
function haversineM(a: Corner, b: Corner): number {
  const R = 6371000;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(b.latitude - a.latitude);
  const dLon = toRad(b.longitude - a.longitude);
  const lat1 = toRad(a.latitude);
  const lat2 = toRad(b.latitude);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

function LiveSchematic({ corners }: { corners: Corner[] }) {
  const { t } = useTranslation();
  const placed = CORNER_ORDER.map((c) => corners.find((x) => x.corner === c.key)).filter(
    (c): c is Corner => !!c && (c.latitude !== 0 || c.longitude !== 0)
  );
  if (placed.length < 2) return null;

  const lat0 = placed[0].latitude;
  const mPerDegLat = 110574;
  const mPerDegLon = 111320 * Math.cos((lat0 * Math.PI) / 180);
  const pts = placed.map((c) => ({
    x: (c.longitude - placed[0].longitude) * mPerDegLon,
    y: (c.latitude - placed[0].latitude) * mPerDegLat,
    corner: c,
  }));

  const xs = pts.map((p) => p.x);
  const ys = pts.map((p) => p.y);
  const minX = Math.min(...xs, 0);
  const maxX = Math.max(...xs, 0);
  const minY = Math.min(...ys, 0);
  const maxY = Math.max(...ys, 0);
  const pad = Math.max(maxX - minX, maxY - minY) * 0.25 + 5;
  const width = maxX - minX + 2 * pad;
  const height = maxY - minY + 2 * pad;

  const closed = placed.length >= 3 ? [...pts, pts[0]] : pts;

  return (
    <div style={{ marginTop: 10 }}>
      <div style={{ fontSize: 11, color: "var(--pk-text-muted)", marginBottom: 4 }}>{t("map.livePreviewHint")}</div>
      <svg
        viewBox={`${minX - pad} ${-(maxY + pad)} ${width} ${height}`}
        style={{ width: "100%", height: 220, background: "var(--pk-card)", border: "1px solid var(--pk-border)", borderRadius: "var(--pk-radius)" }}
      >
        <polyline
          points={closed.map((p) => `${p.x},${-p.y}`).join(" ")}
          fill={placed.length >= 3 ? "rgba(10,159,124,0.08)" : "none"}
          stroke="#0a9f7c"
          strokeWidth={Math.max(width, height) / 200}
        />
        {pts.map((p, i) => (
          <circle key={i} cx={p.x} cy={-p.y} r={Math.max(width, height) / 60} fill="#14302c" />
        ))}
        {pts.slice(0, closed.length - 1).map((p, i) => {
          const next = closed[i + 1];
          if (!next) return null;
          const dist = haversineM(p.corner, next.corner);
          const mx = (p.x + next.x) / 2;
          const my = (p.y + next.y) / 2;
          return (
            <text key={i} x={mx} y={-my} fontSize={Math.max(width, height) / 35} fill="#14302c" textAnchor="middle">
              {dist.toFixed(1)} m
            </text>
          );
        })}
        <text x={maxX + pad * 0.4} y={-(maxY)} fontSize={Math.max(width, height) / 30} fill="#14302c">
          N ↑
        </text>
      </svg>
    </div>
  );
}

export function FieldMap({
  corners,
  onChange,
  onClear,
  suggestedCenter,
}: {
  corners: Corner[];
  onChange: (corners: Corner[]) => void;
  onClear?: () => void;
  /** Auto-geocoded from the farmer's selected village (see
   * FarmerFilingWizard) -- flown to once, only while no corner has been
   * placed yet, so it helps find the plot without ever overriding a pin
   * the operator already placed. */
  suggestedCenter?: { lat: number; lon: number } | null;
}) {
  const { t } = useTranslation();
  const [satellite, setSatellite] = useState(true);
  const [searchText, setSearchText] = useState("");
  const [center, setCenter] = useState<[number, number]>(DEFAULT_CENTER);
  const [flyTarget, setFlyTarget] = useState<{ lat: number; lon: number; nonce: number } | null>(null);
  const [zoomWarning, setZoomWarning] = useState(false);
  const [searchStatus, setSearchStatus] = useState<"idle" | "notFound" | "error">("idle");

  // If reopening a file that already has corners saved, land on the plot
  // straight away instead of the state-wide default view.
  useEffect(() => {
    const first = corners.find((c) => c.latitude !== 0 || c.longitude !== 0);
    if (first) setFlyTarget({ lat: first.latitude, lon: first.longitude, nonce: Date.now() });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!suggestedCenter) return;
    const alreadyPinned = corners.some((c) => c.latitude !== 0 || c.longitude !== 0);
    if (alreadyPinned) return;
    setCenter([suggestedCenter.lat, suggestedCenter.lon]);
    setFlyTarget({ lat: suggestedCenter.lat, lon: suggestedCenter.lon, nonce: Date.now() });
    // Only react to the suggestion itself changing (a new village picked),
    // not to every corners/onChange re-render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [suggestedCenter?.lat, suggestedCenter?.lon]);

  const nextCornerIndex = corners.length < 4 ? corners.length : -1;
  const byKey: Record<string, Corner | undefined> = Object.fromEntries(corners.map((c) => [c.corner, c]));

  function handleMapClick(lat: number, lon: number) {
    if (nextCornerIndex === -1) return;
    setZoomWarning(false);
    const key = CORNER_ORDER[nextCornerIndex].key;
    const next = [...corners, { corner: key, latitude: lat, longitude: lon, sequence: nextCornerIndex }];
    onChange(next);
  }

  function updateCornerField(key: string, field: "latitude" | "longitude", value: number) {
    const existing = corners.find((c) => c.corner === key);
    const merged: Corner = existing
      ? { ...existing, [field]: value }
      : ({ corner: key, latitude: 0, longitude: 0, [field]: value, sequence: corners.length } as Corner);

    onChange(existing ? corners.map((c) => (c.corner === key ? merged : c)) : [...corners, merged]);

    // Typed (rather than clicked) a full lat/lon pair -- go find that land
    // on the map so the operator can point to the other corners.
    if (merged.latitude !== 0 && merged.longitude !== 0) {
      setFlyTarget({ lat: merged.latitude, lon: merged.longitude, nonce: Date.now() });
    }
  }

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!searchText.trim()) return;
    setSearchStatus("idle");
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(
          searchText + ", Maharashtra, India"
        )}`
      );
      const results = await res.json();
      if (results[0]) {
        const lat = parseFloat(results[0].lat);
        const lon = parseFloat(results[0].lon);
        setCenter([lat, lon]);
        setFlyTarget({ lat, lon, nonce: Date.now() });
      } else {
        // A silent no-op here reads as "the button did nothing" — tell
        // the operator plainly so they know to pan/zoom manually instead
        // of re-clicking Search expecting a different result.
        setSearchStatus("notFound");
      }
    } catch {
      // offline / blocked by the proxy — the operator can still pan/zoom
      // manually, but say so rather than failing silently.
      setSearchStatus("error");
    }
  }

  function undoLastCorner() {
    if (corners.length === 0) return;
    const highest = corners.reduce((a, b) => (a.sequence > b.sequence ? a : b));
    onChange(corners.filter((c) => c !== highest));
    setZoomWarning(false);
  }

  const polygonPositions: [number, number][] = CORNER_ORDER.map((c) => byKey[c.key])
    .filter((c): c is Corner => !!c && (c.latitude !== 0 || c.longitude !== 0))
    .map((c) => [c.latitude, c.longitude]);

  return (
    <div>
      <div className="pk-card-title">{t("map.title")}</div>
      <div style={{ fontSize: 12, color: "var(--pk-text-muted)", marginBottom: 8 }}>{t("map.hint")}</div>
      <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
        <form onSubmit={handleSearch} style={{ flex: 1, display: "flex", gap: 6 }}>
          <input
            className="pk-field-inline"
            style={{ flex: 1, padding: "6px 9px", border: "1px solid var(--pk-border)", borderRadius: 6 }}
            placeholder={t("map.search") || ""}
            value={searchText}
            onChange={(e) => {
              setSearchText(e.target.value);
              setSearchStatus("idle");
            }}
          />
          <button className="pk-btn secondary" type="submit">
            {t("common.search")}
          </button>
        </form>
        <button className={"pk-btn " + (satellite ? "" : "secondary")} onClick={() => setSatellite(true)} type="button">
          {t("map.satellite")}
        </button>
        <button className={"pk-btn " + (!satellite ? "" : "secondary")} onClick={() => setSatellite(false)} type="button">
          {t("map.mapView")}
        </button>
        <button className="pk-btn secondary" type="button" disabled={corners.length === 0} onClick={undoLastCorner}>
          {t("map.undoLast")}
        </button>
        <button
          className="pk-btn secondary"
          type="button"
          onClick={() => {
            onChange([]);
            onClear?.(); // also clear on the backend so a stale map-area figure can't linger
          }}
        >
          {t("map.clearPoints")}
        </button>
      </div>

      {searchStatus === "notFound" && (
        <div style={{ fontSize: 12.5, margin: "0 0 8px", color: "var(--pk-danger)" }}>{t("map.searchNotFound")}</div>
      )}
      {searchStatus === "error" && (
        <div style={{ fontSize: 12.5, margin: "0 0 8px", color: "var(--pk-danger)" }}>{t("map.searchError")}</div>
      )}

      <div style={{ height: 360, borderRadius: 8, overflow: "hidden", border: "1px solid var(--pk-border)" }}>
        <MapContainer center={center} zoom={16} style={{ height: "100%", width: "100%" }}>
          {satellite ? (
            <TileLayer
              attribution="Tiles &copy; Esri, Labels &copy; Esri"
              url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
            />
          ) : (
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
          )}
          <ClickCapture onClick={handleMapClick} onTooFarOut={() => setZoomWarning(true)} />
          <FlyToTarget target={flyTarget} />
          {corners.map(
            (c) =>
              (c.latitude !== 0 || c.longitude !== 0) && (
                <Marker
                  key={c.corner}
                  position={[c.latitude, c.longitude]}
                  draggable
                  eventHandlers={{
                    dragend: (e) => {
                      const { lat, lng } = e.target.getLatLng();
                      onChange(corners.map((x) => (x.corner === c.corner ? { ...x, latitude: lat, longitude: lng } : x)));
                    },
                  }}
                />
              )
          )}
          {polygonPositions.length >= 3 && <Polygon positions={polygonPositions} pathOptions={{ color: "#0a9f7c" }} />}
        </MapContainer>
      </div>

      {zoomWarning && (
        <div style={{ fontSize: 12.5, margin: "8px 0", color: "var(--pk-danger)" }}>{t("map.zoomInFirst")}</div>
      )}

      <div style={{ fontSize: 12.5, margin: "8px 0", color: "var(--pk-text-muted)" }}>
        {nextCornerIndex >= 0
          ? t("map.cornerPrompt", { n: nextCornerIndex + 1, label: t(CORNER_ORDER[nextCornerIndex].labelKey) })
          : null}
      </div>

      <div className="pk-card-title" style={{ marginTop: 12 }}>
        {t("map.corners")}
      </div>
      <div className="pk-field-grid">
        {CORNER_ORDER.map(({ key, labelKey }) => (
          <div className="pk-field" key={key}>
            <label>{t(labelKey)}</label>
            <div style={{ display: "flex", gap: 4 }}>
              <input
                type="number"
                step="any"
                placeholder="Latitude"
                value={byKey[key]?.latitude || ""}
                onChange={(e) => updateCornerField(key, "latitude", parseFloat(e.target.value) || 0)}
              />
              <input
                type="number"
                step="any"
                placeholder="Longitude"
                value={byKey[key]?.longitude || ""}
                onChange={(e) => updateCornerField(key, "longitude", parseFloat(e.target.value) || 0)}
              />
            </div>
          </div>
        ))}
      </div>

      <LiveSchematic corners={corners} />
    </div>
  );
}
