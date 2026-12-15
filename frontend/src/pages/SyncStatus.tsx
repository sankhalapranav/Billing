import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useOutbox } from "../lib/useOutbox";
import { runSync } from "../lib/syncEngine";
import { updateEntry, clearSyncedEntries, type OutboxEntry } from "../lib/offlineOutbox";
import { useOnlineStatus } from "../lib/useOnlineStatus";
import { useBusiness } from "../business/BusinessContext";

function badgeClass(status: OutboxEntry["status"]): string {
  switch (status) {
    case "synced":
      return "pk-badge pk-badge--teal";
    case "conflict":
      return "pk-badge pk-badge--rose";
    case "failed":
      return "pk-badge pk-badge--amber";
    case "syncing":
      return "pk-badge pk-badge--blue";
    default:
      return "pk-badge pk-badge--slate";
  }
}

export default function SyncStatus() {
  const { t } = useTranslation();
  const entries = useOutbox();
  const offline = useOnlineStatus();
  const { businesses } = useBusiness();
  const businessName = (id: number | null) => businesses.find((b) => b.id === id)?.name ?? "-";
  const [syncing, setSyncing] = useState(false);

  const pending = entries.filter((e) => e.status === "pending" || e.status === "syncing");
  const failed = entries.filter((e) => e.status === "failed");
  const conflicts = entries.filter((e) => e.status === "conflict");
  const synced = entries.filter((e) => e.status === "synced");

  async function handleSyncNow() {
    setSyncing(true);
    try {
      await runSync();
    } finally {
      setSyncing(false);
    }
  }

  async function dismissConflict(seq: number) {
    await updateEntry(seq, { status: "synced", error: undefined });
  }

  const ordered = [...conflicts, ...failed, ...pending, ...synced];

  return (
    <div>
      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: 10 }}>
          <div>
            <div className="pk-card-title">{t("sync.title")}</div>
            <p style={{ color: "var(--pk-text-muted)", fontSize: 12.5, marginTop: 4 }}>{t("sync.subtitle")}</p>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="pk-btn secondary" type="button" onClick={() => clearSyncedEntries()} disabled={synced.length === 0}>
              {t("sync.clearSynced")}
            </button>
            <button className="pk-btn" type="button" onClick={handleSyncNow} disabled={offline || syncing}>
              {syncing ? t("sync.syncing") : t("sync.syncNow")}
            </button>
          </div>
        </div>

        {offline && (
          <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginTop: 12 }}>
            {t("sync.offlineHint")}
          </div>
        )}

        <div style={{ display: "flex", gap: 10, marginTop: 14, flexWrap: "wrap" }}>
          <span className="pk-badge pk-badge--slate">{t("sync.countPending", { count: pending.length })}</span>
          <span className="pk-badge pk-badge--amber">{t("sync.countFailed", { count: failed.length })}</span>
          <span className="pk-badge pk-badge--rose">{t("sync.countConflicts", { count: conflicts.length })}</span>
          <span className="pk-badge pk-badge--teal">{t("sync.countSynced", { count: synced.length })}</span>
        </div>
      </div>

      <div className="pk-card">
        {ordered.length === 0 ? (
          <p style={{ color: "var(--pk-text-muted)" }}>{t("sync.nothingQueued")}</p>
        ) : (
          <table className="pk-table">
            <thead>
              <tr>
                <th>{t("sync.what")}</th>
                {businesses.length > 1 && <th>Business</th>}
                <th>{t("sync.status")}</th>
                <th>{t("sync.when")}</th>
                <th>{t("sync.detail")}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {ordered.map((e) => (
                <tr key={e.seq}>
                  <td>{e.label}</td>
                  {businesses.length > 1 && <td style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>{businessName(e.businessId)}</td>}
                  <td>
                    <span className={badgeClass(e.status)}>{t(`sync.status.${e.status}`)}</span>
                  </td>
                  <td>{new Date(e.createdAt).toLocaleString()}</td>
                  <td style={{ maxWidth: 360 }}>
                    {e.status === "conflict" && (
                      <div style={{ fontSize: 12 }}>
                        <div>{e.error}</div>
                        {e.conflictCurrent != null && (
                          <details style={{ marginTop: 4 }}>
                            <summary style={{ cursor: "pointer" }}>{t("sync.viewCurrentVersion")}</summary>
                            <pre style={{ whiteSpace: "pre-wrap", fontSize: 11, background: "#f6f6f4", padding: 8, borderRadius: 6 }}>
                              {JSON.stringify(e.conflictCurrent, null, 2)}
                            </pre>
                          </details>
                        )}
                      </div>
                    )}
                    {e.status === "failed" && <span style={{ fontSize: 12, color: "var(--pk-danger)" }}>{e.error}</span>}
                  </td>
                  <td>
                    {e.status === "conflict" && (
                      <button className="pk-btn secondary" type="button" onClick={() => dismissConflict(e.seq)}>
                        {t("sync.dismiss")}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
