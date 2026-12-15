import { useState } from "react";
import { api } from "../../api/client";
import type { SchemeFile } from "../../api/types";

function badgeColor(daysRemaining: number | null): string {
  if (daysRemaining === null) return "var(--pk-text-muted)";
  if (daysRemaining < 0) return "var(--pk-danger)";
  if (daysRemaining <= 7) return "var(--pk-warning-text)";
  return "var(--pk-teal)";
}

function badgeText(daysRemaining: number | null): string {
  if (daysRemaining === null) return "";
  if (daysRemaining < 0) return `Expired ${Math.abs(daysRemaining)} day${Math.abs(daysRemaining) === 1 ? "" : "s"} ago`;
  if (daysRemaining === 0) return "Expires today";
  return `${daysRemaining} day${daysRemaining === 1 ? "" : "s"} remaining`;
}

export function PresanctionPanel({
  schemeFile,
  onUpdated,
}: {
  schemeFile: SchemeFile;
  onUpdated: (sf: SchemeFile) => void;
}) {
  const [number, setNumber] = useState(schemeFile.presanction_number || "");
  const [dateVal, setDateVal] = useState(schemeFile.presanction_date || "");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);

  const isRecorded = schemeFile.status === "presanction_received" || !!schemeFile.presanction_date;

  async function record() {
    if (!number || !dateVal) return;
    setBusy(true);
    try {
      const form = new FormData();
      form.append("presanction_number", number);
      form.append("presanction_date", dateVal);
      if (file) form.append("file", file);
      const res = await fetch(api.printUrl(`/api/scheme-files/${schemeFile.id}/presanction`), {
        method: "POST",
        body: form,
        credentials: "include",
      });
      if (res.ok) {
        const updated = await res.json();
        onUpdated(updated);
        setFile(null);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="pk-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div className="pk-card-title" style={{ margin: 0 }}>
          Pre-sanction (पूर्वसंमती)
        </div>
        {isRecorded && (
          <span
            style={{
              fontSize: 11,
              fontWeight: 700,
              color: badgeColor(schemeFile.presanction_days_remaining),
              border: `1px solid ${badgeColor(schemeFile.presanction_days_remaining)}`,
              borderRadius: 12,
              padding: "3px 10px",
            }}
          >
            {schemeFile.status === "presanction_received" ? "Pre-sanction approved" : schemeFile.status} ·{" "}
            {badgeText(schemeFile.presanction_days_remaining)}
          </span>
        )}
      </div>
      <p style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: 2 }}>
        Valid for 30 days from the date it's granted. Tax invoice / billing is normally issued only after this is on
        file.
      </p>
      <div className="pk-field-grid">
        <div className="pk-field">
          <label>Pre-sanction Number</label>
          <input value={number} onChange={(e) => setNumber(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Pre-sanction Date</label>
          <input type="date" value={dateVal} onChange={(e) => setDateVal(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Pre-sanction Letter</label>
          <input type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        </div>
      </div>
      <button className="pk-btn" type="button" onClick={record} disabled={!number || !dateVal || busy} style={{ marginTop: 8 }}>
        {isRecorded ? "Update pre-sanction" : "Record pre-sanction"}
      </button>
      {schemeFile.presanction_valid_until && (
        <span style={{ fontSize: 11, color: "var(--pk-text-muted)", marginLeft: 10 }}>
          Valid until {schemeFile.presanction_valid_until}
        </span>
      )}
      {schemeFile.presanction_recorded_by && (
        <span style={{ fontSize: 11, color: "var(--pk-text-muted)", marginLeft: 10 }}>
          Recorded by {schemeFile.presanction_recorded_by.name}
        </span>
      )}
    </div>
  );
}
