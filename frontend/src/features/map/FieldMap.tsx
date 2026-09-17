import { useState } from "react";
import { useTranslation } from "react-i18next";
import { MapContainer, Marker, Polygon, TileLayer, useMapEvents } from "react-leaflet";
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

function ClickCapture({ onClick }: { onClick: (lat: number, lon: number) => void }) {
  useMapEvents({
    click(e) {
      onClick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

export function FieldMap({
  corners,
  onChange,
}: {
  corners: Corner[];
  onChange: (corners: Corner[]) => void;
}) {
  const { t } = useTranslation();
  const [satellite, setSatellite] = useState(true);
  const [searchText, setSearchText] = useState("");
  const [center, setCenter] = useState<[number, number]>(DEFAULT_CENTER);

  const nextCornerIndex = corners.length < 4 ? corners.length : -1;
  const byKey: Record<string, Corner | undefined> = Object.fromEntries(corners.map((c) => [c.corner, c]));

  function handleMapClick(lat: number, lon: number) {
    if (nextCornerIndex === -1) return;
    const key = CORNER_ORDER[nextCornerIndex].key;
    const next = [...corners, { corner: key, latitude: lat, longitude: lon, sequence: nextCornerIndex }];
    onChange(next);
  }

  function updateCornerField(key: string, field: "latitude" | "longitude", value: number) {
    const existing = corners.find((c) => c.corner === key);
    if (existing) {
      onChange(corners.map((c) => (c.corner === key ? { ...c, [field]: value } : c)));
    } else {
      const seq = corners.length;
      onChange([...corners, { corner: key, latitude: 0, longitude: 0, [field]: value, sequence: seq } as Corner]);
    }
  }

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!searchText.trim()) return;
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(
          searchText + ", Maharashtra, India"
        )}`
      );
      const results = await res.json();
      if (results[0]) setCenter([parseFloat(results[0].lat), parseFloat(results[0].lon)]);
    } catch {
      /* offline / blocked — the operator can still pan/zoom manually */
    }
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
            onChange={(e) => setSearchText(e.target.value)}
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
        <button className="pk-btn secondary" type="button" onClick={() => onChange([])}>
          {t("map.clearPoints")}
        </button>
      </div>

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
          <ClickCapture onClick={handleMapClick} />
          {corners.map(
            (c) =>
              (c.latitude !== 0 || c.longitude !== 0) && <Marker key={c.corner} position={[c.latitude, c.longitude]} />
          )}
          {polygonPositions.length >= 3 && <Polygon positions={polygonPositions} pathOptions={{ color: "#0a9f7c" }} />}
        </MapContainer>
      </div>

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
    </div>
  );
}
