import { useState } from "react";
import { api } from "../../api/client";
import { statusBadgeClass } from "../../lib/statusBadge";
import type { SchemeFile } from "../../api/types";

const STAGES: { status: string; label: string; dateField: keyof SchemeFile | null }[] = [
  { status: "being_prepared", label: "Being Prepared", dateField: null },
  { status: "presanction_received", label: "Pre-sanction Received", dateField: "presanction_date" },
  { status: "set_installed", label: "Set Installed", dateField: "set_installed_date" },
  { status: "subsidy_claimed", label: "Subsidy Claimed", dateField: "subsidy_claimed_date" },
  { status: "subsidy_received", label: "Subsidy Received", dateField: "subsidy_received_date" },
];

export function ApplicationStatusPanel({
  schemeFile,
  onUpdated,
}: {
  schemeFile: SchemeFile;
  onUpdated: (sf: SchemeFile) => void;
}) {
  const [dateVal, setDateVal] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const currentIndex = STAGES.findIndex((s) => s.status === schemeFile.status);
  const nextStage = currentIndex >= 1 && currentIndex < STAGES.length - 1 ? STAGES[currentIndex + 1] : null;

  async function advance() {
    if (!nextStage) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await api.post<SchemeFile>(`/api/scheme-files/${schemeFile.id}/advance/${nextStage.status}`, {
        date: dateVal || undefined,
      });
      onUpdated(updated);
      setDateVal("");
    } catch (e: any) {
      setError(e.message || "Could not update the status.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="pk-card">
      <div className="pk-card-title">Application Status</div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
        {STAGES.map((s, i) => (
          <span
            key={s.status}
            className={`pk-badge ${statusBadgeClass(s.status)}`}
            style={{ opacity: i <= currentIndex ? 1 : 0.35 }}
          >
            {s.label}
            {s.dateField && (schemeFile[s.dateField] as string | null) ? ` · ${schemeFile[s.dateField]}` : ""}
          </span>
        ))}
      </div>

      {error && (
        <div className="pk-checklist-item" style={{ background: "#fdeaea", color: "#a83a3a", marginBottom: 8 }}>
          {error}
        </div>
      )}

      {currentIndex < 1 ? (
        <p style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>
          Record the pre-sanction above before advancing this application further.
        </p>
      ) : nextStage ? (
        <div style={{ display: "flex", alignItems: "flex-end", gap: 10 }}>
          <div className="pk-field">
            <label>Date (optional, defaults to today)</label>
            <input type="date" value={dateVal} onChange={(e) => setDateVal(e.target.value)} />
          </div>
          <button className="pk-btn" type="button" onClick={advance} disabled={busy}>
            {busy ? "Saving..." : `Mark ${nextStage.label}`}
          </button>
        </div>
      ) : (
        <p style={{ fontSize: 12, color: "var(--pk-teal-dark)" }}>Subsidy received -- this application is complete.</p>
      )}
    </div>
  );
}
