import { Fragment, useState } from "react";
import { Navigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import type { ManufacturerRequest } from "../api/types";

// The review queue for brief's "Request New Manufacturer... must go
// through Super Admin approval" -- a cross-business concern (one
// reviewer sees every business's requests in one place), so this page
// is gated purely on the signed-in account's own is_superadmin flag,
// never on a BusinessMembership role (see USER_ROLES_AND_PERMISSIONS.md).
// The real enforcement is server-side (app/services/permissions.py::
// require_superadmin) -- this client-side check only decides whether to
// show the screen at all, same as every other capability check in this
// app.
export default function ManufacturerRequestsAdmin() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<"pending" | "all">("pending");
  const [rejectingId, setRejectingId] = useState<number | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const requests = useQuery({
    queryKey: ["manufacturer-requests-admin", statusFilter],
    queryFn: () =>
      api.get<ManufacturerRequest[]>(`/api/manufacturer-requests${statusFilter === "pending" ? "?status=pending" : ""}`),
    enabled: !!user?.is_superadmin,
  });

  if (user && !user.is_superadmin) {
    return <Navigate to="/settings" replace />;
  }

  async function approve(id: number) {
    setError(null);
    setBusyId(id);
    try {
      await api.post(`/api/manufacturer-requests/${id}/approve`);
      qc.invalidateQueries({ queryKey: ["manufacturer-requests-admin"] });
    } catch (e: any) {
      setError(e.message || "Could not approve that request.");
    } finally {
      setBusyId(null);
    }
  }

  async function reject(id: number) {
    if (!rejectReason.trim()) return;
    setError(null);
    setBusyId(id);
    try {
      await api.post(`/api/manufacturer-requests/${id}/reject`, { reason: rejectReason.trim() });
      setRejectingId(null);
      setRejectReason("");
      qc.invalidateQueries({ queryKey: ["manufacturer-requests-admin"] });
    } catch (e: any) {
      setError(e.message || "Could not reject that request.");
    } finally {
      setBusyId(null);
    }
  }

  const rows = requests.data ?? [];

  return (
    <div>
      <div className="pk-page-header">
        <h1>Manufacturer Requests</h1>
      </div>

      <div className="pk-card">
        <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
          Businesses submit these when a manufacturer isn't in the shared master list yet. Approving one makes it
          searchable in the master for every business -- it does NOT authorise it for whoever requested it; they still
          have to pick it from the search and authorise it themselves, under their own GSTIN's 2-manufacturer cap.
        </div>
        <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
          <button
            className={statusFilter === "pending" ? "pk-btn" : "pk-btn secondary"}
            type="button"
            onClick={() => setStatusFilter("pending")}
          >
            Pending
          </button>
          <button className={statusFilter === "all" ? "pk-btn" : "pk-btn secondary"} type="button" onClick={() => setStatusFilter("all")}>
            All
          </button>
        </div>

        {error && (
          <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 10 }}>
            {error}
          </div>
        )}

        {rows.length === 0 ? (
          <div style={{ fontSize: 13, color: "var(--pk-text-muted)" }}>
            {statusFilter === "pending" ? "Nothing waiting for review." : "No requests yet."}
          </div>
        ) : (
          <table className="pk-table">
            <thead>
              <tr>
                <th>Manufacturer</th>
                <th>Requested by</th>
                <th>Contact</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <Fragment key={r.id}>
                  <tr>
                    <td>
                      {r.name}
                      {r.address && <div style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>{r.address}</div>}
                    </td>
                    <td>{r.requesting_business_name ?? `Business #${r.requested_by_business_id}`}</td>
                    <td style={{ fontSize: 12 }}>
                      {r.contact_person || ""}
                      {r.mobile ? ` · ${r.mobile}` : ""}
                    </td>
                    <td>
                      {r.status === "pending" && <span className="pk-badge">PENDING</span>}
                      {r.status === "approved" && <span className="pk-badge" style={{ background: "var(--pk-teal-light)" }}>APPROVED</span>}
                      {r.status === "rejected" && <span style={{ color: "var(--pk-danger)", fontSize: 12 }}>Rejected</span>}
                    </td>
                    <td style={{ display: "flex", gap: 6 }}>
                      {r.status === "pending" && (
                        <>
                          <button
                            className="pk-btn secondary"
                            type="button"
                            disabled={busyId === r.id}
                            onClick={() => approve(r.id)}
                            style={{ padding: "4px 10px", fontSize: 12.5 }}
                          >
                            Approve
                          </button>
                          <button
                            className="pk-btn secondary"
                            type="button"
                            disabled={busyId === r.id}
                            onClick={() => setRejectingId(rejectingId === r.id ? null : r.id)}
                            style={{ padding: "4px 10px", fontSize: 12.5 }}
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                  {rejectingId === r.id && (
                    <tr>
                      <td colSpan={5} style={{ background: "var(--pk-rose-light)" }}>
                        <div style={{ display: "flex", gap: 6, alignItems: "center", padding: "6px 0" }}>
                          <input
                            placeholder="Reason for rejecting"
                            value={rejectReason}
                            onChange={(e) => setRejectReason(e.target.value)}
                            style={{ flex: 1 }}
                          />
                          <button
                            className="pk-btn"
                            type="button"
                            disabled={!rejectReason.trim() || busyId === r.id}
                            onClick={() => reject(r.id)}
                          >
                            Confirm reject
                          </button>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
