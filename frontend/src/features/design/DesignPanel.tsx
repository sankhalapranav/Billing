import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../../api/client";
import type { BoqItem, DesignSelectionPolygon } from "../../api/types";

interface DesignLine {
  points: [number, number][];
  length_m: number;
}

interface DesignComponent {
  id: number;
  component_type: string;
  x_m: number;
  y_m: number;
  spec: string | null;
  qty: number;
}

interface GenerateResult {
  area_ha: number;
  suggested_lateral_length_m: number;
  estimated_plants: number;
  estimated_drippers: number;
  lateral_count: number;
  submain_count: number;
  mainline_count?: number;
  total_mainline_length_m?: number;
  laterals: DesignLine[];
  submains: DesignLine[];
  mainlines?: DesignLine[];
}

// Toolbar entries -- the reference app's own component palette for
// placing fittings by hand on top of the auto-generated lateral/submain
// layout (valves, filters, grommets, takeoffs), rather than the layout
// being a static, read-only preview image.
const COMPONENT_TYPES: { type: string; labelKey: string; icon: string; color: string }[] = [
  { type: "valve", labelKey: "design.componentValve", icon: "V", color: "#1d6fd6" },
  { type: "filter", labelKey: "design.componentFilter", icon: "F", color: "#0a9f7c" },
  { type: "grommet", labelKey: "design.componentGrommet", icon: "G", color: "#d97706" },
  { type: "takeoff", labelKey: "design.componentTakeoff", icon: "T", color: "#e11d48" },
];

export function DesignPanel({
  schemeFileId,
  designId,
  landParcelId,
  selectionsVersion,
  onDesignCreated,
  onBoqChanged,
}: {
  schemeFileId: number;
  designId: number | null;
  /** When set, lets the operator pick one of the parcel's saved partial-
   * area selections to generate from instead of the whole parcel -- see
   * LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md. Omitted/null just
   * hides the picker; generation then uses the full parcel as before. */
  landParcelId?: number | null;
  /** Bump this (e.g. a counter) whenever FieldMap's own selections change
   * -- landParcelId alone never does, so without this the installation-
   * area picker below keeps showing whatever list it first fetched, even
   * after a selection is added/edited/deleted in the sibling map card. */
  selectionsVersion?: number;
  onDesignCreated: (id: number) => void;
  onBoqChanged: (items: BoqItem[]) => void;
}) {
  const { t } = useTranslation();
  const [orientation, setOrientation] = useState("auto");
  const [submainCount, setSubmainCount] = useState(1);
  const [scale, setScale] = useState(10);
  const [result, setResult] = useState<GenerateResult | null>(null);
  const [components, setComponents] = useState<DesignComponent[]>([]);
  const [placingType, setPlacingType] = useState<string | null>(null);
  // The water source's own position isn't a DesignComponent (it's a
  // dedicated field on Design itself, consumed by the backend's
  // route_mainline() -- see designs.py::generate()) -- but it's placed on
  // this same canvas, the same click-to-place way as a component.
  // water_source_x_m/y_m default to (0, 0), a real point in this frame,
  // not "unset" -- waterSourceSet is the only honest "has anyone actually
  // placed one" signal (see Design.water_source_set's own comment).
  const [waterSourceSet, setWaterSourceSet] = useState(false);
  const [waterSourceX, setWaterSourceX] = useState(0);
  const [waterSourceY, setWaterSourceY] = useState(0);
  const [placingWaterSource, setPlacingWaterSource] = useState(false);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const dragRef = useRef<number | null>(null);

  const [selections, setSelections] = useState<DesignSelectionPolygon[]>([]);
  const [selectionPolygonId, setSelectionPolygonId] = useState<number | "">("");
  const [generatedFromSelectionId, setGeneratedFromSelectionId] = useState<number | null>(null);
  // "generated" | "stale" (a linked selection was edited after this
  // design's layout was generated -- see land_parcels.py::update_selection)
  // | "draft" (never generated) | null (no design yet).
  const [designStatus, setDesignStatus] = useState<string | null>(null);
  // Set at the end of generate() to the id it just produced a fresh,
  // authoritative `result` for. The restore effect below only has a
  // cheaper GET /api/designs/{id} to work with, which doesn't return
  // area_ha/suggested_lateral_length_m at all (hence the 0 placeholders
  // below) -- so it must never re-run for an id generate() just handled,
  // or it wins the race against generate()'s own setResult and silently
  // replaces the real area/length with those placeholder zeros. This was
  // a real, reproducible bug found via live UI testing, not hypothetical.
  const justGeneratedIdRef = useRef<number | null>(null);

  useEffect(() => {
    if (!landParcelId || landParcelId <= 0) return;
    api
      .get<{ selections: DesignSelectionPolygon[] }>(`/api/land-parcels/${landParcelId}/selections`)
      .then((res) => setSelections(res.selections))
      .catch(() => setSelections([]));
  }, [landParcelId, selectionsVersion]);

  // Restore a previously generated layout + its placed components when
  // reopening a scheme file, instead of only ever showing whatever the
  // last /generate call returned in this browser session.
  useEffect(() => {
    if (!designId || designId === justGeneratedIdRef.current) return;
    api
      .get<{
        status: string;
        laterals: DesignLine[];
        submains: DesignLine[];
        mainlines: DesignLine[];
        components: DesignComponent[];
        estimated_plants: number | null;
        estimated_drippers: number | null;
        water_source_set: boolean;
        water_source_x_m: number;
        water_source_y_m: number;
      }>(`/api/designs/${designId}`)
      .then((d) => {
        if (d.laterals.length || d.submains.length) {
          setResult({
            area_ha: 0,
            suggested_lateral_length_m: 0,
            estimated_plants: d.estimated_plants || 0,
            estimated_drippers: d.estimated_drippers || 0,
            lateral_count: d.laterals.length,
            submain_count: d.submains.length,
            mainline_count: d.mainlines.length,
            total_mainline_length_m: d.mainlines.reduce((sum, m) => sum + m.length_m, 0),
            laterals: d.laterals,
            submains: d.submains,
            mainlines: d.mainlines,
          });
        }
        setComponents(d.components || []);
        setDesignStatus(d.status);
        setWaterSourceSet(d.water_source_set);
        setWaterSourceX(d.water_source_x_m);
        setWaterSourceY(d.water_source_y_m);
      })
      .catch(() => undefined);
  }, [designId]);

  async function generate() {
    setBusy(true);
    setError(null);
    try {
      let id = designId;
      const design = await api.post<{ id: number }>(`/api/scheme-files/${schemeFileId}/design`, {
        orientation_mode: orientation,
        submain_count: submainCount,
        scale_cm_to_m: scale,
        // "" (no selection picked) -> null -> generate() uses the full
        // parcel, exactly as it always has. Never silently falls back to
        // the full parcel when a selection WAS picked -- if that
        // selection no longer exists, the backend 400s instead (surfaced
        // as `error` below), rather than this quietly generating against
        // the whole field.
        design_selection_polygon_id: selectionPolygonId === "" ? null : selectionPolygonId,
        water_source_set: waterSourceSet,
        water_source_x_m: waterSourceX,
        water_source_y_m: waterSourceY,
      });
      id = design.id;
      // Must be set BEFORE onDesignCreated below: that call changes the
      // `designId` prop, which the restore effect's dependency array
      // reacts to immediately (synchronously on the next render) -- long
      // before this function's own `await` on /generate resolves. Setting
      // the ref only after that await (as a first attempt here did) is
      // too late: the effect's guard check would already have run and
      // lost the race, fetching the design's lines early (before
      // /generate has even persisted them) and overwriting the real
      // result with its area_ha/suggested_lateral_length_m = 0
      // placeholders once it resolves.
      justGeneratedIdRef.current = id;
      onDesignCreated(id);
      const gen = await api.post<GenerateResult>(`/api/designs/${id}/generate`);
      setResult(gen);
      setDesignStatus("generated");
      setGeneratedFromSelectionId(selectionPolygonId === "" ? null : selectionPolygonId);
    } catch (e: any) {
      // A failed generate must never leave a PREVIOUS successful result
      // on screen looking current -- that reads as "this is the design
      // for what's selected now," which is exactly wrong if, say, the
      // selection just picked was deleted out from under this call.
      setResult(null);
      setDesignStatus(null);
      setError(e.message || "Could not generate the design.");
    } finally {
      setBusy(false);
    }
  }

  async function useCalculated() {
    if (!designId) return;
    setBusy(true);
    try {
      const items = await api.post<BoqItem[]>(`/api/scheme-files/${schemeFileId}/boq/use-calculated`);
      onBoqChanged(items);
    } finally {
      setBusy(false);
    }
  }

  const bounds =
    result && [...result.laterals, ...result.submains].length
      ? computeBounds([
          ...[...result.laterals, ...result.submains, ...(result.mainlines || [])].flatMap((l) => l.points),
          // The water source often sits outside the field itself -- include
          // it so the canvas/viewBox actually extends to show it (and so
          // screenToModel's click math stays correct while it's visible).
          ...(waterSourceSet ? [[waterSourceX, waterSourceY] as [number, number]] : []),
        ])
      : null;

  function screenToModel(clientX: number, clientY: number): [number, number] | null {
    const svg = svgRef.current;
    if (!svg || !bounds) return null;
    const pt = svg.createSVGPoint();
    pt.x = clientX;
    pt.y = clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm) return null;
    const svgPoint = pt.matrixTransform(ctm.inverse());
    const x_m = svgPoint.x;
    const y_m = bounds.minY * 2 + bounds.height - svgPoint.y;
    return [x_m, y_m];
  }

  async function handleCanvasClick(e: React.MouseEvent<SVGSVGElement>) {
    if (placingWaterSource) {
      const model = screenToModel(e.clientX, e.clientY);
      if (!model) return;
      setWaterSourceX(model[0]);
      setWaterSourceY(model[1]);
      setWaterSourceSet(true);
      setPlacingWaterSource(false);
      // Not persisted here -- the next "Generate Design" click sends it
      // along with every other setting (orientation, submain count, ...),
      // same as changing any of those fields does. Until then this is
      // just a preview marker, same as a component is before its own POST
      // below -- except a component DOES save immediately; keeping the
      // two consistent isn't worth a second effect-ordering hazard here.
      return;
    }
    if (!placingType || !designId) return;
    const model = screenToModel(e.clientX, e.clientY);
    if (!model) return;
    const [x_m, y_m] = model;
    const created = await api.post<DesignComponent>(`/api/designs/${designId}/components`, {
      component_type: placingType,
      x_m,
      y_m,
      qty: 1,
    });
    setComponents((prev) => [...prev, created]);
  }

  function handleComponentPointerDown(e: React.PointerEvent<SVGGElement>, id: number) {
    e.stopPropagation();
    e.preventDefault();
    (e.target as Element).setPointerCapture(e.pointerId);
    dragRef.current = id;
    setSelectedId(id);
  }

  function handleComponentPointerMove(e: React.PointerEvent<SVGSVGElement>) {
    if (dragRef.current == null) return;
    const model = screenToModel(e.clientX, e.clientY);
    if (!model) return;
    const [x_m, y_m] = model;
    setComponents((prev) => prev.map((c) => (c.id === dragRef.current ? { ...c, x_m, y_m } : c)));
  }

  async function handleComponentPointerUp() {
    if (dragRef.current == null || !designId) return;
    const id = dragRef.current;
    dragRef.current = null;
    const component = components.find((c) => c.id === id);
    if (!component) return;
    await api.put(`/api/designs/${designId}/components/${id}`, {
      component_type: component.component_type,
      x_m: component.x_m,
      y_m: component.y_m,
      spec: component.spec,
      qty: component.qty,
    });
  }

  async function removeSelected() {
    if (selectedId == null || !designId) return;
    await api.delete(`/api/designs/${designId}/components/${selectedId}`);
    setComponents((prev) => prev.filter((c) => c.id !== selectedId));
    setSelectedId(null);
  }

  const selected = components.find((c) => c.id === selectedId) || null;

  return (
    <div>
      <div className="pk-field-grid" style={{ marginBottom: 12 }}>
        <div className="pk-field">
          <label>Orientation</label>
          <select value={orientation} onChange={(e) => setOrientation(e.target.value)}>
            <option value="auto">Automatic</option>
            <option value="horizontal">Horizontal</option>
            <option value="vertical">Vertical</option>
          </select>
        </div>
        <div className="pk-field">
          <label>{t("design.submains")}</label>
          <input type="number" min={1} value={submainCount} onChange={(e) => setSubmainCount(Number(e.target.value))} />
        </div>
        <div className="pk-field">
          <label>{t("design.scale")}</label>
          <input type="number" value={scale} onChange={(e) => setScale(Number(e.target.value))} />
        </div>
        {selections.length > 0 && (
          <div className="pk-field">
            <label>{t("design.installationArea")}</label>
            <select
              value={selectionPolygonId}
              onChange={(e) => setSelectionPolygonId(e.target.value === "" ? "" : Number(e.target.value))}
            >
              <option value="">{t("design.installationAreaFullParcel")}</option>
              {selections.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.selected_area_ha.toFixed(2)} ha)
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="pk-field" style={{ alignSelf: "end" }}>
          <button className="pk-btn" onClick={generate} disabled={busy} type="button">
            {t("design.generate")}
          </button>
        </div>
      </div>

      {result && selections.length > 0 && (
        <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
          {generatedFromSelectionId
            ? t("design.generatedForSelection", {
                name: selections.find((s) => s.id === generatedFromSelectionId)?.name || generatedFromSelectionId,
              })
            : t("design.generatedForFullParcel")}
        </div>
      )}

      {!error && designStatus === "stale" && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-amber-light, #fef3c7)", color: "var(--pk-amber-text, #92400e)" }}>
          {t("design.staleWarning")}
        </div>
      )}

      {error && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)" }}>
          {error}
        </div>
      )}

      {result && (
        <>
          <div className="pk-stat-grid">
            <MiniStat label={t("farmer.area")} value={result.area_ha} />
            <MiniStat label={t("design.suggestedLateral")} value={`${result.suggested_lateral_length_m.toFixed(0)} m`} />
            <MiniStat label={t("design.estimatedPlants")} value={result.estimated_plants} />
            <MiniStat label={t("design.drippers")} value={result.estimated_drippers} />
            <MiniStat label="Laterals" value={result.lateral_count} />
            {waterSourceSet && (
              <MiniStat
                label={t("design.mainlineLength")}
                value={result.mainline_count ? `${(result.total_mainline_length_m || 0).toFixed(0)} m` : t("design.mainlineNotYetGenerated")}
              />
            )}
          </div>

          {designId && (
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", margin: "10px 0" }}>
              {COMPONENT_TYPES.map((ct) => (
                <button
                  key={ct.type}
                  type="button"
                  className="pk-btn secondary"
                  style={{
                    borderColor: ct.color,
                    color: placingType === ct.type ? "#fff" : ct.color,
                    background: placingType === ct.type ? ct.color : "transparent",
                  }}
                  onClick={() => setPlacingType((cur) => (cur === ct.type ? null : ct.type))}
                >
                  <b style={{ marginRight: 6 }}>{ct.icon}</b>
                  {t(ct.labelKey)}
                </button>
              ))}
              <button
                type="button"
                className="pk-btn secondary"
                style={{
                  borderColor: "#1d6fd6",
                  color: placingWaterSource ? "#fff" : "#1d6fd6",
                  background: placingWaterSource ? "#1d6fd6" : "transparent",
                }}
                onClick={() => {
                  setPlacingType(null);
                  setPlacingWaterSource((cur) => !cur);
                }}
              >
                <b style={{ marginRight: 6 }}>W</b>
                {t(waterSourceSet ? "design.moveWaterSource" : "design.placeWaterSource")}
              </button>
              {(placingType || placingWaterSource) && (
                <span style={{ fontSize: 12, color: "var(--pk-text-muted)", alignSelf: "center" }}>
                  {t("design.clickToPlace")}
                </span>
              )}
            </div>
          )}

          {bounds && (
            <svg
              ref={svgRef}
              viewBox={`${bounds.minX - 5} ${bounds.minY - 5} ${bounds.width + 10} ${bounds.height + 10}`}
              style={{
                width: "100%",
                height: 320,
                background: "var(--pk-card)",
                border: "1px solid var(--pk-border)",
                borderRadius: "var(--pk-radius)",
                cursor: placingType || placingWaterSource ? "crosshair" : "default",
                touchAction: "none",
                userSelect: "none",
              }}
              onClick={handleCanvasClick}
              onPointerMove={handleComponentPointerMove}
              onPointerUp={handleComponentPointerUp}
            >
              <g transform={`scale(1,-1) translate(0, ${-(bounds.minY * 2 + bounds.height)})`}>
                {result.laterals.map((l, i) => (
                  <polyline
                    key={"lat" + i}
                    points={l.points.map((p) => p.join(",")).join(" ")}
                    fill="none"
                    stroke="#0a9f7c"
                    strokeWidth={bounds.width / 300}
                  />
                ))}
                {result.submains.map((l, i) => (
                  <polyline
                    key={"sm" + i}
                    points={l.points.map((p) => p.join(",")).join(" ")}
                    fill="none"
                    stroke="#14302c"
                    strokeDasharray={bounds.width / 60}
                    strokeWidth={bounds.width / 150}
                  />
                ))}
                {(result.mainlines || []).map((l, i) => (
                  <polyline
                    key={"ml" + i}
                    points={l.points.map((p) => p.join(",")).join(" ")}
                    fill="none"
                    stroke="#1d6fd6"
                    strokeWidth={bounds.width / 110}
                  />
                ))}
                {waterSourceSet && (
                  <g transform={`translate(${waterSourceX}, ${waterSourceY})`}>
                    <circle r={Math.max(bounds.width / 80, 0.7)} fill="#fff" stroke="#1d6fd6" strokeWidth={bounds.width / 300} />
                    <circle r={Math.max(bounds.width / 220, 0.25)} fill="#1d6fd6" />
                  </g>
                )}
                {components.map((c) => {
                  const def = COMPONENT_TYPES.find((ct) => ct.type === c.component_type);
                  const r = Math.max(bounds.width / 90, 0.6);
                  return (
                    <g
                      key={c.id}
                      transform={`translate(${c.x_m}, ${c.y_m})`}
                      onPointerDown={(e) => handleComponentPointerDown(e, c.id)}
                      style={{ cursor: "grab" }}
                    >
                      <circle
                        r={r}
                        fill={def?.color || "#888"}
                        stroke={selectedId === c.id ? "#111" : "#fff"}
                        strokeWidth={selectedId === c.id ? r / 6 : r / 10}
                      />
                      <text
                        textAnchor="middle"
                        dominantBaseline="central"
                        fontSize={r}
                        fill="#fff"
                        transform="scale(1,-1)"
                        style={{ fontWeight: 700, userSelect: "none" }}
                      >
                        {def?.icon || "?"}
                      </text>
                    </g>
                  );
                })}
              </g>
            </svg>
          )}

          {bounds && (result.mainlines || []).length > 0 && (
            <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", margin: "4px 0 0" }}>
              <span style={{ display: "inline-block", width: 14, height: 3, background: "#1d6fd6", marginRight: 4, verticalAlign: "middle" }} />
              {t("design.mainlineLegend")}
            </div>
          )}

          {selected && (
            <div className="pk-card" style={{ marginTop: 8, padding: 10, display: "flex", gap: 10, alignItems: "center" }}>
              <b>{t(COMPONENT_TYPES.find((ct) => ct.type === selected.component_type)?.labelKey || "")}</b>
              <label style={{ fontSize: 12 }}>
                {t("design.qty")}{" "}
                <input
                  type="number"
                  min={1}
                  style={{ width: 60 }}
                  value={selected.qty}
                  onChange={async (e) => {
                    const qty = Number(e.target.value) || 1;
                    setComponents((prev) => prev.map((c) => (c.id === selected.id ? { ...c, qty } : c)));
                    if (designId) {
                      await api.put(`/api/designs/${designId}/components/${selected.id}`, {
                        component_type: selected.component_type,
                        x_m: selected.x_m,
                        y_m: selected.y_m,
                        spec: selected.spec,
                        qty,
                      });
                    }
                  }}
                />
              </label>
              <button className="pk-btn secondary" type="button" onClick={removeSelected}>
                {t("common.delete")}
              </button>
            </div>
          )}

          <div style={{ marginTop: 10 }}>
            <button className="pk-btn secondary" onClick={useCalculated} disabled={busy} type="button">
              {t("design.useCalculatedCounts")}
            </button>
            {designId && (
              <button
                className="pk-btn secondary"
                style={{ marginLeft: 8 }}
                type="button"
                onClick={() => window.open(api.printUrl(`/api/designs/${designId}/print`), "_blank")}
              >
                {t("common.preview")} / {t("common.print")}
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="pk-stat-card">
      <div className="pk-stat-label">{label}</div>
      <div className="pk-stat-value" style={{ fontSize: 17 }}>
        {value}
      </div>
    </div>
  );
}

function computeBounds(points: [number, number][]) {
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  const minX = Math.min(...xs);
  const minY = Math.min(...ys);
  return { minX, minY, width: Math.max(...xs) - minX, height: Math.max(...ys) - minY };
}
