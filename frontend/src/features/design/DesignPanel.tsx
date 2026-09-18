import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../../api/client";
import type { BoqItem } from "../../api/types";

interface GenerateResult {
  area_ha: number;
  suggested_lateral_length_m: number;
  estimated_plants: number;
  estimated_drippers: number;
  lateral_count: number;
  submain_count: number;
  laterals: { points: [number, number][]; length_m: number }[];
  submains: { points: [number, number][]; length_m: number }[];
}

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
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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
        <div className="pk-checklist-item" style={{ background: "#fdeaea", color: "#a83a3a" }}>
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

          {bounds && (
            <svg
              viewBox={`${bounds.minX - 5} ${bounds.minY - 5} ${bounds.width + 10} ${bounds.height + 10}`}
              style={{ width: "100%", height: 280, background: "#fbfcfc", border: "1px solid var(--pk-border)", borderRadius: 8 }}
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
              </g>
            </svg>
          )}

          <button className="pk-btn secondary" style={{ marginTop: 10 }} onClick={useCalculated} disabled={busy} type="button">
            {t("design.useCalculatedCounts")}
          </button>
          {designId && (
            <button
              className="pk-btn secondary"
              style={{ marginTop: 10, marginLeft: 8 }}
              type="button"
              onClick={() => window.open(api.printUrl(`/api/designs/${designId}/print`), "_blank")}
            >
              {t("common.preview")} / {t("common.print")}
            </button>
          )}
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
