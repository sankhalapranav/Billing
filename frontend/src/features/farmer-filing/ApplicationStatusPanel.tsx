import { useState } from "react";
import { api } from "../../api/client";
import { statusBadgeClass } from "../../lib/statusBadge";
import type { SchemeFile } from "../../api/types";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

const STAGES: {
  status: string;
  label: string;
  dateField: keyof SchemeFile | null;
  amountField?: keyof SchemeFile;
}[] = [
  { status: "being_prepared", label: "Being Prepared", dateField: null },
  { status: "presanction_received", label: "Pre-sanction Received", dateField: "presanction_date" },
  { status: "set_installed", label: "Set Installed", dateField: "set_installed_date" },
  {
    status: "subsidy_claimed",
    label: "Subsidy Claimed",
    dateField: "subsidy_claimed_date",
    amountField: "subsidy_claimed_amount_paise",
  },
  {
    status: "subsidy_received",
    label: "Subsidy Received",
    dateField: "subsidy_received_date",
    amountField: "subsidy_received_amount_paise",
  },
];

export function ApplicationStatusPanel({
  schemeFile,
  onUpdated,
  quotedSubsidyPaise,
}: {
  schemeFile: SchemeFile;
  onUpdated: (sf: SchemeFile) => void;
  // The Quotation's own up-front estimate (Quotation.subsidy_paise), shown
  // alongside what was actually claimed/received so a mismatch is visible
  // instead of silently living in two unconnected places.
  quotedSubsidyPaise?: number | null;
}) {
  const [dateVal, setDateVal] = useState("");
  const [amountVal, setAmountVal] = useState("");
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
        amount_paise: nextStage.amountField && amountVal ? Math.round(Number(amountVal) * 100) : undefined,
      });
      onUpdated(updated);
      setDateVal("");
      setAmountVal("");
    } catch (e: any) {
      setError(e.message || "Could not update the status.");
    } finally {
      setBusy(false);
    }
  }

  const claimedPaise = schemeFile.subsidy_claimed_amount_paise;
  const receivedPaise = schemeFile.subsidy_received_amount_paise;
  // A mismatch worth flagging -- more than a trivial rounding gap between
  // what was quoted vs. actually claimed/received, in either direction.
  const mismatchPaise =
    quotedSubsidyPaise != null
      ? (receivedPaise ?? claimedPaise) != null && Math.abs((receivedPaise ?? claimedPaise)! - quotedSubsidyPaise) > 100
      : false;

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
            {s.amountField && (schemeFile[s.amountField] as number | null) != null
              ? ` · ₹${rupees(schemeFile[s.amountField] as number)}`
              : ""}
          </span>
        ))}
      </div>

      {(quotedSubsidyPaise != null || claimedPaise != null || receivedPaise != null) && (
        <div
          className="pk-checklist-item"
          style={
            mismatchPaise
              ? { background: "#fef3c7", color: "#92400e", marginBottom: 10 }
              : { color: "var(--pk-text-muted)", marginBottom: 10 }
          }
        >
          Govt. subsidy — Quoted: ₹{quotedSubsidyPaise != null ? rupees(quotedSubsidyPaise) : "—"} · Claimed: ₹
          {claimedPaise != null ? rupees(claimedPaise) : "—"} · Received: ₹
          {receivedPaise != null ? rupees(receivedPaise) : "—"}
          {mismatchPaise ? " (doesn't match the quoted estimate)" : ""}
        </div>
      )}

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
        <div style={{ display: "flex", alignItems: "flex-end", gap: 10, flexWrap: "wrap" }}>
          <div className="pk-field">
            <label>Date (optional, defaults to today)</label>
            <input type="date" value={dateVal} onChange={(e) => setDateVal(e.target.value)} />
          </div>
          {nextStage.amountField && (
            <div className="pk-field">
              <label>Amount ₹ (optional)</label>
              <input type="number" value={amountVal} onChange={(e) => setAmountVal(e.target.value)} style={{ width: 130 }} />
            </div>
          )}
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
