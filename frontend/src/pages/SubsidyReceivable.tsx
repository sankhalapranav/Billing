import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

interface SubsidySchemeRow {
  scheme_id: number;
  scheme_name: string;
  claimed_paise: number;
  received_paise: number;
  pending_paise: number;
  file_count: number;
}

interface SubsidyReceivableResponse {
  total_claimed_paise: number;
  total_received_paise: number;
  total_pending_paise: number;
  by_scheme: SubsidySchemeRow[];
}

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

// Brief §5.7's "separate farmer receivable from government subsidy
// receivable" -- this reads only SchemeFile.subsidy_claimed/received_
// amount_paise, never Payment/Invoice/the farmer ledger, so this total
// can never double-count or be confused with what a farmer themselves
// owes the shop.
export default function SubsidyReceivable() {
  const { t } = useTranslation();

  const summary = useQuery({
    queryKey: ["subsidy-receivable"],
    queryFn: () => api.get<SubsidyReceivableResponse>("/api/reports/subsidy-receivable"),
  });

  const data = summary.data;

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("subsidyReceivable.title")}</h1>
      </div>

      <div className="pk-card">
        <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>{t("subsidyReceivable.description")}</div>
      </div>

      {data && (
        <>
          <div className="pk-stat-grid">
            <div className="pk-stat-card pk-stat-card--teal">
              <div className="pk-stat-label">{t("subsidyReceivable.totalClaimed")}</div>
              <div className="pk-stat-value">₹{rupees(data.total_claimed_paise)}</div>
            </div>
            <div className="pk-stat-card pk-stat-card--blue">
              <div className="pk-stat-label">{t("subsidyReceivable.totalReceived")}</div>
              <div className="pk-stat-value">₹{rupees(data.total_received_paise)}</div>
            </div>
            <div className="pk-stat-card pk-stat-card--amber">
              <div className="pk-stat-label">{t("subsidyReceivable.totalPending")}</div>
              <div className="pk-stat-value">₹{rupees(data.total_pending_paise)}</div>
            </div>
          </div>

          <div className="pk-card">
            <div className="pk-card-title">{t("subsidyReceivable.byScheme")}</div>
            {data.by_scheme.length === 0 ? (
              <div style={{ fontSize: 13, color: "var(--pk-text-muted)" }}>{t("subsidyReceivable.noData")}</div>
            ) : (
              <table className="pk-table">
                <thead>
                  <tr>
                    <th>{t("subsidyReceivable.scheme")}</th>
                    <th>{t("subsidyReceivable.claimed")}</th>
                    <th>{t("subsidyReceivable.received")}</th>
                    <th>{t("subsidyReceivable.pending")}</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {data.by_scheme.map((row) => (
                    <tr key={row.scheme_id}>
                      <td>{row.scheme_name}</td>
                      <td>₹{rupees(row.claimed_paise)}</td>
                      <td>₹{rupees(row.received_paise)}</td>
                      <td>₹{rupees(row.pending_paise)}</td>
                      <td style={{ color: "var(--pk-text-muted)", fontSize: 12 }}>
                        {t("subsidyReceivable.fileCount", { count: row.file_count })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </div>
  );
}
