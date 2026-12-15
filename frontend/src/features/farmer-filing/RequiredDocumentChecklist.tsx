import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { DocumentChecklistItem } from "../../api/types";

const STATUS_LABEL: Record<string, string> = {
  verified: "Verified",
  rejected: "Rejected",
  pending: "Uploaded, pending verification",
};

const STATUS_COLOR: Record<string, string> = {
  verified: "var(--pk-teal-dark)",
  rejected: "var(--pk-danger)",
  pending: "var(--pk-amber)",
};

// Distinguishes "the farmer handed this in" from "the shop actually
// checked it" -- Delivery Challan creation is gated on verification,
// not just upload (see DeliveryChallanPanel's own blocking error).
export function RequiredDocumentChecklist({ schemeFileId, farmerId }: { schemeFileId: number; farmerId: number }) {
  const queryClient = useQueryClient();
  const [rejectingId, setRejectingId] = useState<number | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);

  const checklist = useQuery({
    queryKey: ["document-checklist", schemeFileId],
    queryFn: () => api.get<DocumentChecklistItem[]>(`/api/scheme-files/${schemeFileId}/document-checklist`),
  });

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ["document-checklist", schemeFileId] });
  }

  async function verify(documentId: number) {
    setBusyId(documentId);
    try {
      await api.post(`/api/farmers/${farmerId}/documents/${documentId}/verify`, {});
      refresh();
    } finally {
      setBusyId(null);
    }
  }

  async function reject(documentId: number) {
    if (!rejectReason.trim()) return;
    setBusyId(documentId);
    try {
      await api.post(`/api/farmers/${farmerId}/documents/${documentId}/reject`, { reason: rejectReason.trim() });
      setRejectingId(null);
      setRejectReason("");
      refresh();
    } finally {
      setBusyId(null);
    }
  }

  const items = checklist.data || [];
  const pendingGating = items.filter((i) => i.gates_delivery && i.verification_status !== "verified");

  return (
    <div>
      <div className="pk-card-title">Document Checklist</div>
      {pendingGating.length > 0 && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-warning-bg)", color: "var(--pk-warning-text)", marginBottom: 10 }}>
          Delivery Challan is blocked until these are verified: {pendingGating.map((i) => i.label).join(", ")}
        </div>
      )}
      <table className="pk-table">
        <thead>
          <tr>
            <th>Document</th>
            <th>Status</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.doc_type}>
              <td>{item.label}</td>
              <td style={{ color: item.uploaded ? STATUS_COLOR[item.verification_status || "pending"] : "var(--pk-text-muted)" }}>
                {item.uploaded ? STATUS_LABEL[item.verification_status || "pending"] : "Not uploaded"}
                {item.verification_status === "rejected" && item.rejection_reason ? ` — ${item.rejection_reason}` : ""}
              </td>
              <td>
                {item.uploaded && item.verification_status !== "verified" && item.document_id && (
                  <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                    <button
                      className="pk-btn secondary"
                      type="button"
                      disabled={busyId === item.document_id}
                      onClick={() => verify(item.document_id!)}
                    >
                      Verify
                    </button>
                    {rejectingId === item.document_id ? (
                      <>
                        <input
                          placeholder="Reason"
                          value={rejectReason}
                          onChange={(e) => setRejectReason(e.target.value)}
                          style={{ width: 140 }}
                        />
                        <button
                          className="pk-btn danger"
                          type="button"
                          disabled={busyId === item.document_id || !rejectReason.trim()}
                          onClick={() => reject(item.document_id!)}
                        >
                          Confirm Reject
                        </button>
                      </>
                    ) : (
                      <button className="pk-btn danger" type="button" onClick={() => setRejectingId(item.document_id!)}>
                        Reject
                      </button>
                    )}
                  </div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
