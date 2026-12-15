import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../../api/client";
import type { BoqItem } from "../../api/types";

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
  laterals: DesignLine[];
  submains: DesignLine[];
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
  onDesignCreated,
  onBoqChanged,
}: {
  schemeFileId: number;
  designId: number | null;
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
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const dragRef = useRef<number | null>(null);

  // Restore a previously generated layout + its placed components when
  // reopening a scheme file, instead of only ever showing whatever the
  // last /generate call returned in this browser session.
  useEffect(() => {
    if (!designId) return;
    api
      .get<{ laterals: DesignLine[]; submains: DesignLine[]; components: DesignComponent[]; estimated_plants: number | null; estimated_drippers: number | null }>(
        `/api/designs/${designId}`
      )
      .then((d) => {
        if (d.laterals.length || d.submains.length) {
          setResult({
            area_ha: 0,
            suggested_lateral_length_m: 0,
            estimated_plants: d.estimated_plants || 0,
            estimated_drippers: d.estimated_drippers || 0,
            lateral_count: d.laterals.length,
            submain_count: d.submains.length,
            laterals: d.laterals,
            submains: d.submains,
          });
        }
        setComponents(d.components || []);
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
      });
      id = design.id;
      onDesignCreated(id);
      const gen = await api.post<GenerateResult>(`/api/designs/${id}/generate`);
      setResult(gen);
    } catch (e: any) {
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
      ? computeBounds([...result.laterals, ...result.submains].flatMap((l) => l.points))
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
        <div className="pk-field" style={{ alignSelf: "end" }}>
          <button className="pk-btn" onClick={generate} disabled={busy} type="button">
            {t("design.generate")}
          </button>
        </div>
      </div>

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
              {placingType && (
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
                cursor: placingType ? "crosshair" : "default",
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
