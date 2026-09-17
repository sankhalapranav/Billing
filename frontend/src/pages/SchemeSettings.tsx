import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { GovtRecordLink, Scheme } from "../api/types";

export default function SchemeSettings() {
  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<Scheme[]>("/api/schemes") });
  const pocra = (schemes.data || []).find((s) => s.code === "POCRA");
  const settings = useQuery({
    queryKey: ["scheme-settings", pocra?.id],
    queryFn: () => api.get<any>(`/api/schemes/${pocra!.id}/settings`),
    enabled: !!pocra,
  });
  const rates = useQuery({
    queryKey: ["subsidy-rates", pocra?.id],
    queryFn: () => api.get<any[]>(`/api/schemes/${pocra!.id}/subsidy-rates`),
    enabled: !!pocra,
  });
  const govtLinks = useQuery({ queryKey: ["govt-links"], queryFn: () => api.get<GovtRecordLink[]>("/api/govt-record-links") });

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">File Defaults</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>HSN No.</label>
            <input defaultValue={settings.data?.hsn_no || ""} readOnly />
          </div>
          <div className="pk-field">
            <label>Financial Year</label>
            <input defaultValue={settings.data?.financial_year || ""} readOnly />
          </div>
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Subsidy Rates — what the department pays</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Revision</th>
              <th>SC/ST</th>
              <th>Small (≤2 ha)</th>
              <th>Others (&gt;2 ha)</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(rates.data || []).map((r) => (
              <tr key={r.id}>
                <td>{r.revision_label}</td>
                <td>{r.sc_st_pct}%</td>
                <td>{r.small_farmer_pct}%</td>
                <td>{r.other_pct}%</td>
                <td>{r.is_active && <span className="pk-badge">IN USE</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 8 }}>
          Each file keeps the revision it was claimed under, so an old folder still prints the figures the
          department was given. Rates are added, never edited.
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Government Records Links</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Label</th>
              <th>URL</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(govtLinks.data || []).map((l) => (
              <tr key={l.id}>
                <td>{l.label_en}</td>
                <td style={{ fontSize: 11.5, color: "var(--pk-text-muted)" }}>{l.url}</td>
                <td>
                  <button className="pk-btn secondary" type="button" onClick={() => window.open(l.url, "_blank")}>
                    Open
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 8 }}>
          Opens in your browser, never inside this window. Only http and https addresses work.
        </div>
      </div>
    </div>
  );
}
