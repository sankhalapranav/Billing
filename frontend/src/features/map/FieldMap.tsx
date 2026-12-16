import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { MapContainer, Marker, Polygon, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import type { Corner, DesignSelectionPolygon, SelectionVertex } from "../../api/types";
import { api } from "../../api/client";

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

// Distinct from the original boundary's green (#0a9f7c) and cycled across
// saved selections so two overlapping-allowed selections stay visually
// distinguishable on the map.
const SELECTION_COLORS = ["#d97706", "#1d6fd6", "#9333ea", "#dc2626", "#0891b2"];
const DRAFT_COLOR = "#d97706";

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
  parcelId,
  boundaryLocked,
  boundarySource,
  boundaryVerificationStatus,
  onSelectionsChanged,
}: {
  corners: Corner[];
  onChange: (corners: Corner[]) => void;
  onClear?: () => void;
  /** Auto-geocoded from the farmer's selected village (see
   * FarmerFilingWizard) -- flown to once, only while no corner has been
   * placed yet, so it helps find the plot without ever overriding a pin
   * the operator already placed. */
  suggestedCenter?: { lat: number; lon: number } | null;
  /** The saved parcel's real (server-assigned, positive) id. Partial-area
   * selection is a separate feature from corner-marking above and only
   * makes sense once the parcel exists on the server with a boundary
   * already saved -- so the whole section below is hidden until this is
   * set. Never pass a negative/local-only offline-queue id here. */
  parcelId?: number | null;
  boundaryLocked?: boolean;
  boundarySource?: string | null;
  boundaryVerificationStatus?: string | null;
  /** Fired after any successful selection create/update/delete, so a
   * parent that shows its own summary (e.g. which selection a design is
   * generating from) can refetch rather than going stale. */
  onSelectionsChanged?: () => void;
}) {
  const { t } = useTranslation();
  const [satellite, setSatellite] = useState(true);
  const [searchText, setSearchText] = useState("");
  const [center, setCenter] = useState<[number, number]>(DEFAULT_CENTER);
  const [flyTarget, setFlyTarget] = useState<{ lat: number; lon: number; nonce: number } | null>(null);
  const [zoomWarning, setZoomWarning] = useState(false);
  const [searchStatus, setSearchStatus] = useState<"idle" | "notFound" | "error">("idle");

  // Leaflet's TileLayer fails silently by default -- a blocked/unreachable
  // tile host just leaves an empty grey square, which looks identical to
  // "still loading" to a real user. Watch the actual tile events so a
  // genuine failure (not just a slow one) surfaces as a visible banner
  // instead, per "never silently show an empty grey map as working."
  // Any already-drawn boundary/selection markers are untouched either way
  // -- they're separate Leaflet layers, not part of the tile layer.
  const [tileStatus, setTileStatus] = useState<"loading" | "ok" | "error">("loading");
  const tileOkCountRef = useRef(0);
  const tileErrCountRef = useRef(0);
  useEffect(() => {
    // A fresh TileLayer mounts whenever the Satellite/Map toggle flips --
    // watch it from scratch rather than keep judging it by the old layer's
    // counts.
    tileOkCountRef.current = 0;
    tileErrCountRef.current = 0;
    setTileStatus("loading");
  }, [satellite]);
  const tileEventHandlers = useMemo(
    () => ({
      tileload: () => {
        tileOkCountRef.current += 1;
        setTileStatus("ok");
      },
      tileerror: () => {
        tileErrCountRef.current += 1;
        // Only flag it while nothing has loaded yet -- an isolated tile
        // 404 at the edge of coverage is normal and shouldn't alarm a user
        // who can already see most of the map just fine.
        if (tileOkCountRef.current === 0) setTileStatus("error");
      },
    }),
    []
  );

  // ---- Partial-area selection (DesignSelectionPolygon) ----
  const [selections, setSelections] = useState<DesignSelectionPolygon[]>([]);
  const [originalAreaHa, setOriginalAreaHa] = useState<number | null>(null);
  const [remainingAreaHa, setRemainingAreaHa] = useState<number | null>(null);
  const [selectionsLoading, setSelectionsLoading] = useState(false);
  const [selectionsError, setSelectionsError] = useState<string | null>(null);
  // null = not drawing; {} = drawing a brand-new one; {id} = editing an existing one.
  const [draft, setDraft] = useState<{ id: number | null; name: string; allowOverlap: boolean; points: SelectionVertex[] } | null>(null);
  const [draftSaving, setDraftSaving] = useState(false);
  const [draftError, setDraftError] = useState<string | null>(null);

  async function refetchSelections() {
    if (!parcelId || parcelId <= 0) return;
    setSelectionsLoading(true);
    setSelectionsError(null);
    try {
      const res = await api.get<{ selections: DesignSelectionPolygon[]; original_area_ha: number | null; remaining_area_ha: number }>(
        `/api/land-parcels/${parcelId}/selections`
      );
      setSelections(res.selections);
      setOriginalAreaHa(res.original_area_ha);
      setRemainingAreaHa(res.remaining_area_ha);
    } catch (e: any) {
      setSelectionsError(e.message || "Could not load saved selections.");
    } finally {
      setSelectionsLoading(false);
    }
  }

  useEffect(() => {
    refetchSelections();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [parcelId]);

  function startNewSelection() {
    setDraftError(null);
    setDraft({ id: null, name: "", allowOverlap: false, points: [] });
  }

  function startEditingSelection(s: DesignSelectionPolygon) {
    setDraftError(null);
    setDraft({
      id: s.id,
      name: s.name,
      allowOverlap: s.overlap_authorized,
      points: s.corners.map((c, i) => ({ latitude: c.latitude, longitude: c.longitude, sequence: i })),
    });
  }

  function cancelDraft() {
    setDraft(null);
    setDraftError(null);
  }

  function removeLastDraftPoint() {
    if (!draft || draft.points.length === 0) return;
    setDraft({ ...draft, points: draft.points.slice(0, -1) });
  }

  async function saveDraft() {
    if (!draft || !parcelId) return;
    if (draft.points.length < 3) {
      setDraftError(t("map.selectionNeedsPoints"));
      return;
    }
    if (!draft.name.trim()) {
      setDraftError(t("map.selectionNeedsName"));
      return;
    }
    setDraftSaving(true);
    setDraftError(null);
    const body = {
      name: draft.name.trim(),
      corners: draft.points.map((p, i) => ({ latitude: p.latitude, longitude: p.longitude, sequence: i })),
      allow_overlap: draft.allowOverlap,
    };
    try {
      if (draft.id) {
        await api.put(`/api/land-parcels/${parcelId}/selections/${draft.id}`, body);
      } else {
        await api.post(`/api/land-parcels/${parcelId}/selections`, body);
      }
      setDraft(null);
      await refetchSelections();
      onSelectionsChanged?.();
    } catch (e: any) {
      // The backend's own messages are already written for a human
      // (e.g. "must be fully inside the original parcel boundary") --
      // surface them directly rather than a generic failure.
      setDraftError(e.message || "Could not save this selection.");
    } finally {
      setDraftSaving(false);
    }
  }

  async function deleteSelection(s: DesignSelectionPolygon) {
    if (!parcelId) return;
    if (!window.confirm(t("map.confirmDeleteSelection", { name: s.name }) as string)) return;
    try {
      await api.delete(`/api/land-parcels/${parcelId}/selections/${s.id}`);
      await refetchSelections();
      onSelectionsChanged?.();
    } catch (e: any) {
      setSelectionsError(e.message || "Could not delete this selection.");
    }
  }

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
    // While drawing/editing a selection, clicks add a vertex to the draft
    // polygon instead of the original boundary's corners -- the two
    // drawing modes are mutually exclusive, and the original boundary is
    // never touched by this path.
    if (draft) {
      setZoomWarning(false);
      setDraft({ ...draft, points: [...draft.points, { latitude: lat, longitude: lon, sequence: draft.points.length }] });
      return;
    }
    if (nextCornerIndex === -1 || boundaryLocked) return;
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
        <button className="pk-btn secondary" type="button" disabled={corners.length === 0 || !!boundaryLocked} onClick={undoLastCorner}>
          {t("map.undoLast")}
        </button>
        <button
          className="pk-btn secondary"
          type="button"
          disabled={!!boundaryLocked}
          onClick={() => {
            onChange([]);
            onClear?.(); // also clear on the backend so a stale map-area figure can't linger
          }}
        >
          {t("map.clearPoints")}
        </button>
      </div>

      {(boundaryLocked || boundarySource) && (
        <div
          style={{
            fontSize: 12,
            margin: "0 0 8px",
            padding: "6px 10px",
            borderRadius: 6,
            background: boundaryLocked ? "var(--pk-amber-light, #fff7e6)" : "var(--pk-card)",
            border: "1px solid var(--pk-border)",
          }}
        >
          {boundaryLocked ? "🔒 " + t("map.boundaryLocked") : "🔓 " + t("map.boundaryUnlocked")}
          {boundarySource && (
            <span style={{ marginLeft: 10, color: "var(--pk-text-muted)" }}>
              {t("map.boundarySourceLabel")}: {boundarySource}
              {boundaryVerificationStatus ? ` (${boundaryVerificationStatus})` : ""}
            </span>
          )}
        </div>
      )}

      {searchStatus === "notFound" && (
        <div style={{ fontSize: 12.5, margin: "0 0 8px", color: "var(--pk-danger)" }}>{t("map.searchNotFound")}</div>
      )}
      {searchStatus === "error" && (
        <div style={{ fontSize: 12.5, margin: "0 0 8px", color: "var(--pk-danger)" }}>{t("map.searchError")}</div>
      )}

      {tileStatus === "error" && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 8 }}>
          {satellite ? t("map.tileLoadErrorSatellite") : t("map.tileLoadErrorStandard")}
        </div>
      )}

      <div style={{ height: 360, borderRadius: 8, overflow: "hidden", border: "1px solid var(--pk-border)" }}>
        <MapContainer center={center} zoom={16} style={{ height: "100%", width: "100%" }}>
          {satellite ? (
            <TileLayer
              attribution="Tiles &copy; Esri, Labels &copy; Esri"
              url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
              eventHandlers={tileEventHandlers}
            />
          ) : (
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              eventHandlers={tileEventHandlers}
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
                  draggable={!boundaryLocked}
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

          {/* Saved selections -- a different colour per selection, never
              the original boundary's green, so the two concepts are never
              visually confused. The one currently being edited is skipped
              here and drawn by the draft polygon below instead. */}
          {selections
            .filter((s) => s.id !== draft?.id)
            .map((s, i) => {
              const positions: [number, number][] = s.corners.map((c) => [c.latitude, c.longitude]);
              if (positions.length < 3) return null;
              const color = SELECTION_COLORS[i % SELECTION_COLORS.length];
              return (
                <Polygon key={s.id} positions={positions} pathOptions={{ color, fillOpacity: 0.15 }}>
                  <Tooltip permanent direction="center" className="pk-map-selection-label">
                    {s.name} ({s.selected_area_ha.toFixed(2)} ha)
                  </Tooltip>
                </Polygon>
              );
            })}

          {/* The in-progress draft polygon, dashed, with a draggable
              marker per vertex so a mis-placed point can be fixed the
              same way an original corner can. */}
          {draft && draft.points.length >= 1 && (
            <>
              {draft.points.map((p, i) => (
                <Marker
                  key={i}
                  position={[p.latitude, p.longitude]}
                  draggable
                  eventHandlers={{
                    dragend: (e) => {
                      const { lat, lng } = e.target.getLatLng();
                      setDraft({
                        ...draft,
                        points: draft.points.map((pt, idx) => (idx === i ? { ...pt, latitude: lat, longitude: lng } : pt)),
                      });
                    },
                  }}
                />
              ))}
              {draft.points.length >= 3 && (
                <Polygon
                  positions={draft.points.map((p) => [p.latitude, p.longitude]) as [number, number][]}
                  pathOptions={{ color: DRAFT_COLOR, dashArray: "6,6", fillOpacity: 0.1 }}
                />
              )}
            </>
          )}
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
                disabled={!!boundaryLocked}
                onChange={(e) => updateCornerField(key, "latitude", parseFloat(e.target.value) || 0)}
              />
              <input
                type="number"
                step="any"
                placeholder="Longitude"
                value={byKey[key]?.longitude || ""}
                disabled={!!boundaryLocked}
                onChange={(e) => updateCornerField(key, "longitude", parseFloat(e.target.value) || 0)}
              />
            </div>
          </div>
        ))}
      </div>

      <LiveSchematic corners={corners} />

      {parcelId && parcelId > 0 && corners.length >= 3 && (
        <div className="pk-card" style={{ marginTop: 16 }}>
          <div className="pk-card-title">{t("map.selectionsTitle")}</div>
          <div style={{ fontSize: 12, color: "var(--pk-text-muted)", marginBottom: 8 }}>{t("map.selectionsHint")}</div>

          <div style={{ display: "flex", gap: 14, flexWrap: "wrap", fontSize: 12.5, marginBottom: 10 }}>
            <span>
              {t("map.originalAreaLabel")}: <b>{originalAreaHa != null ? originalAreaHa.toFixed(2) : "-"} ha</b>
            </span>
            {selections.map((s, i) => (
              <span key={s.id} style={{ color: SELECTION_COLORS[i % SELECTION_COLORS.length] }}>
                {s.name}: <b>{s.selected_area_ha.toFixed(2)} ha</b>
              </span>
            ))}
            <span>
              {t("map.remainingAreaLabel")}: <b>{remainingAreaHa != null ? remainingAreaHa.toFixed(2) : "-"} ha</b>
            </span>
          </div>

          {selectionsError && (
            <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 8 }}>
              {selectionsError}
            </div>
          )}

          {!draft && (
            <button className="pk-btn" type="button" onClick={startNewSelection} disabled={selectionsLoading}>
              {t("map.newSelection")}
            </button>
          )}

          {draft && (
            <div style={{ border: "1px dashed var(--pk-border)", borderRadius: 8, padding: 10, marginTop: 8 }}>
              <div style={{ fontSize: 12.5, marginBottom: 6, color: "var(--pk-text-muted)" }}>
                {t(draft.id ? "map.editSelectionHint" : "map.newSelectionHint")}
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center", marginBottom: 8 }}>
                <input
                  className="pk-field-inline"
                  style={{ padding: "6px 9px", border: "1px solid var(--pk-border)", borderRadius: 6 }}
                  placeholder={t("map.selectionNamePlaceholder") || ""}
                  value={draft.name}
                  onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                />
                <label style={{ fontSize: 12.5, display: "flex", alignItems: "center", gap: 4 }}>
                  <input
                    type="checkbox"
                    checked={draft.allowOverlap}
                    onChange={(e) => setDraft({ ...draft, allowOverlap: e.target.checked })}
                  />
                  {t("map.allowOverlap")}
                </label>
                <span style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>
                  {t("map.pointsPlaced", { n: draft.points.length })}
                </span>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="pk-btn secondary" type="button" onClick={removeLastDraftPoint} disabled={draft.points.length === 0}>
                  {t("map.removeLastPoint")}
                </button>
                <button className="pk-btn" type="button" onClick={saveDraft} disabled={draftSaving}>
                  {draftSaving ? t("common.loading") : t("map.saveSelection")}
                </button>
                <button className="pk-btn secondary" type="button" onClick={cancelDraft} disabled={draftSaving}>
                  {t("map.cancelSelection")}
                </button>
              </div>
              {draftError && (
                <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginTop: 8 }}>
                  {draftError}
                </div>
              )}
            </div>
          )}

          {selections.length > 0 && (
            <div style={{ marginTop: 12 }}>
              {selections.map((s, i) => (
                <div
                  key={s.id}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    padding: "6px 0",
                    borderTop: "1px solid var(--pk-border)",
                  }}
                >
                  <span
                    style={{
                      display: "inline-block",
                      width: 12,
                      height: 12,
                      borderRadius: 3,
                      background: SELECTION_COLORS[i % SELECTION_COLORS.length],
                    }}
                  />
                  <span style={{ flex: 1, fontSize: 13 }}>
                    {s.name} — {s.selected_area_ha.toFixed(2)} ha
                    {s.overlap_authorized ? ` (${t("map.allowOverlap")})` : ""}
                  </span>
                  <button className="pk-btn secondary" type="button" onClick={() => startEditingSelection(s)} disabled={!!draft}>
                    {t("map.editSelection")}
                  </button>
                  <button className="pk-btn secondary" type="button" onClick={() => deleteSelection(s)} disabled={!!draft}>
                    {t("map.deleteSelection")}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {parcelId && parcelId > 0 && corners.length < 3 && (
        <div style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: 12 }}>{t("map.saveParcelFirst")}</div>
      )}
    </div>
  );
}
