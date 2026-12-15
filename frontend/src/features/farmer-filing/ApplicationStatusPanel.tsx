import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { statusBadgeClass } from "../../lib/statusBadge";
import type { SchemeFile } from "../../api/types";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

interface PipelineStage {
  status: string;
  label: string;
}

// Mirrors backend/app/services/status_pipeline.py's STAGE_DATE_FIELD --
// which SchemeFile column holds each stage's date, purely for display
// here (the backend endpoint already enforces the real sequence/fields;
// this just knows where to read them back from).
const DATE_FIELD: Record<string, keyof SchemeFile> = {
  selection_pending: "selection_date",
  presanction_received: "presanction_date",
  documents_verified: "documents_verified_date",
  tax_invoice_issued: "tax_invoice_issued_date",
  set_installed: "set_installed_date",
  subsidy_claimed: "subsidy_claimed_date",
  subsidy_received: "subsidy_received_date",
};

const AMOUNT_FIELD: Record<string, keyof SchemeFile> = {
  subsidy_claimed: "subsidy_claimed_amount_paise",
  subsidy_received: "subsidy_received_amount_paise",
};

// Presanction has its own dedicated panel/endpoint (letter upload, not
// just a date) -- never advanced through this generic button.
const MANUAL_ADVANCE_EXCLUDED = new Set(["being_prepared", "presanction_received", "tax_invoice_issued"]);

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

  // Never hardcoded -- POCRA and MahaDBT/PMKSY follow different real
  // government sequences (MahaDBT alone has a lottery/selection step and
  // its own document-verification stage), so the frontend asks the
  // backend which stages this file's own scheme actually goes through.
  const pipeline = useQuery({
    queryKey: ["status-pipeline", schemeFile.id],
    queryFn: () => api.get<PipelineStage[]>(`/api/scheme-files/${schemeFile.id}/status-pipeline`),
  });
  const stages = pipeline.data || [];

  const currentIndex = stages.findIndex((s) => s.status === schemeFile.status);
  const next = currentIndex >= 0 && currentIndex < stages.length - 1 ? stages[currentIndex + 1] : null;
  // tax_invoice_issued sets itself automatically when the Tax Invoice is
  // actually created -- skip straight past it for the manual button so
  // the shop isn't asked to click something that already happened, or
  // that hasn't happened yet and shouldn't be faked by a click.
  const nextManual = next && MANUAL_ADVANCE_EXCLUDED.has(next.status) ? null : next;
  const presanctionNotYetDone = currentIndex < stages.findIndex((s) => s.status === "presanction_received");

  async function advance() {
    if (!nextManual) return;
    setBusy(true);
    setError(null);
    try {
      const amountField = AMOUNT_FIELD[nextManual.status];
      const updated = await api.post<SchemeFile>(`/api/scheme-files/${schemeFile.id}/advance/${nextManual.status}`, {
        date: dateVal || undefined,
        amount_paise: amountField && amountVal ? Math.round(Number(amountVal) * 100) : undefined,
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

  if (stages.length === 0) return null;

  return (
    <div className="pk-card">
      <div className="pk-card-title">Application Status</div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
        {stages.map((s, i) => {
          const dateField = DATE_FIELD[s.status];
          const amountField = AMOUNT_FIELD[s.status];
          const dateVal = dateField ? (schemeFile[dateField] as string | null) : null;
          const amountValStage = amountField ? (schemeFile[amountField] as number | null) : null;
          return (
            <span key={s.status} className={`pk-badge ${statusBadgeClass(s.status)}`} style={{ opacity: i <= currentIndex ? 1 : 0.35 }}>
              {s.label}
              {dateVal ? ` · ${dateVal}` : ""}
              {amountValStage != null ? ` · ₹${rupees(amountValStage)}` : ""}
            </span>
          );
        })}
      </div>

      {(quotedSubsidyPaise != null || claimedPaise != null || receivedPaise != null) && (
        <div
          className="pk-checklist-item"
          style={
            mismatchPaise
              ? { background: "var(--pk-warning-bg)", color: "var(--pk-warning-text)", marginBottom: 10 }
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
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 8 }}>
          {error}
        </div>
      )}

      {presanctionNotYetDone ? (
        <p style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>
          Record the pre-sanction above before advancing this application further.
        </p>
      ) : nextManual ? (
        <div style={{ display: "flex", alignItems: "flex-end", gap: 10, flexWrap: "wrap" }}>
          <div className="pk-field">
            <label>Date (optional, defaults to today)</label>
            <input type="date" value={dateVal} onChange={(e) => setDateVal(e.target.value)} />
          </div>
          {AMOUNT_FIELD[nextManual.status] && (
            <div className="pk-field">
              <label>Amount ₹ (optional)</label>
              <input type="number" value={amountVal} onChange={(e) => setAmountVal(e.target.value)} style={{ width: 130 }} />
            </div>
          )}
          <button className="pk-btn" type="button" onClick={advance} disabled={busy}>
            {busy ? "Saving..." : `Mark ${nextManual.label}`}
          </button>
        </div>
      ) : next ? (
        <p style={{ fontSize: 12, color: "var(--pk-text-muted)" }}>
          Waiting on {next.label.toLowerCase()} -- {next.status === "tax_invoice_issued" ? "issue the Tax Invoice above to advance this automatically." : "nothing to click yet."}
        </p>
      ) : (
        <p style={{ fontSize: 12, color: "var(--pk-teal-dark)" }}>This application has completed its pipeline.</p>
      )}
    </div>
  );
}
