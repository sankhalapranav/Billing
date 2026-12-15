import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { JointHolder } from "../../api/types";

const CONSENT_LABEL: Record<string, string> = {
  pending: "Pending",
  consented: "Consented",
  declined: "Declined",
};

const CONSENT_COLOR: Record<string, string> = {
  pending: "var(--pk-amber)",
  consented: "var(--pk-teal-dark)",
  declined: "var(--pk-danger)",
};

// Other account holders on a shared gat number -- each one signs their
// own copy of the Appendix-19 consent letter (papers.py's
// render_pmksy_joint_holder_consent) separately, so consent is tracked
// per holder, not as one yes/no for the whole file.
export function JointHoldersPanel({ schemeFileId }: { schemeFileId: number }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [shareNote, setShareNote] = useState("");
  const [busyId, setBusyId] = useState<number | string | null>(null);

  const holders = useQuery({
    queryKey: ["joint-holders", schemeFileId],
    queryFn: () => api.get<JointHolder[]>(`/api/scheme-files/${schemeFileId}/joint-holders`),
  });

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ["joint-holders", schemeFileId] });
  }

  async function add() {
    if (!name.trim()) return;
    setBusyId("new");
    try {
      await api.post(`/api/scheme-files/${schemeFileId}/joint-holders`, {
        name: name.trim(),
        share_note: shareNote.trim() || undefined,
      });
      setName("");
      setShareNote("");
      refresh();
    } finally {
      setBusyId(null);
    }
  }

  async function setConsent(holder: JointHolder, consent_status: string) {
    setBusyId(holder.id);
    try {
      await api.put(`/api/scheme-files/${schemeFileId}/joint-holders/${holder.id}`, {
        name: holder.name,
        share_note: holder.share_note || undefined,
        consent_status,
      });
      refresh();
    } finally {
      setBusyId(null);
    }
  }

  async function remove(holder: JointHolder) {
    setBusyId(holder.id);
    try {
      await api.delete(`/api/scheme-files/${schemeFileId}/joint-holders/${holder.id}`);
      refresh();
    } finally {
      setBusyId(null);
    }
  }

  const items = holders.data || [];

  return (
    <div>
      <div className="pk-card-title">Other Account Holders (Joint Holding)</div>
      {items.length > 0 && (
        <table className="pk-table" style={{ marginBottom: 10 }}>
          <thead>
            <tr>
              <th>Name</th>
              <th>Share Note</th>
              <th>Consent</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.map((h) => (
              <tr key={h.id}>
                <td>{h.name}</td>
                <td>{h.share_note || "—"}</td>
                <td>
                  <select
                    value={h.consent_status}
                    disabled={busyId === h.id}
                    onChange={(e) => setConsent(h, e.target.value)}
                    style={{ color: CONSENT_COLOR[h.consent_status] }}
                  >
                    {Object.entries(CONSENT_LABEL).map(([k, label]) => (
                      <option key={k} value={k}>
                        {label}
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <button className="pk-btn danger" type="button" disabled={busyId === h.id} onClick={() => remove(h)}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div style={{ display: "flex", alignItems: "flex-end", gap: 10, flexWrap: "wrap" }}>
        <div className="pk-field">
          <label>Holder's Name</label>
          <input value={name} onChange={(e) => setName(e.target.value)} style={{ width: 180 }} />
        </div>
        <div className="pk-field">
          <label>Share Note (optional)</label>
          <input value={shareNote} onChange={(e) => setShareNote(e.target.value)} style={{ width: 180 }} />
        </div>
        <button className="pk-btn" type="button" disabled={!name.trim() || busyId === "new"} onClick={add}>
          {busyId === "new" ? "Adding..." : "Add Holder"}
        </button>
      </div>
      <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 6 }}>
        Each holder signs their own Appendix-19 consent letter (see Papers below). Mark it Consented or Declined once
        signed, so the file shows exactly who still needs to sign.
      </div>
    </div>
  );
}
