import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { GovtRecordLink, Scheme } from "../api/types";

export default function SchemeSettings() {
  const qc = useQueryClient();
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
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api.get<any[]>("/api/manufacturing-companies") });
  const [companyName, setCompanyName] = useState("");
  const [companyRep, setCompanyRep] = useState("");

  async function addCompany() {
    if (!companyName.trim()) return;
    await api.post("/api/manufacturing-companies", { name: companyName, technical_representative_name: companyRep || null });
    setCompanyName("");
    setCompanyRep("");
    qc.invalidateQueries({ queryKey: ["companies"] });
  }

  async function saveRep(companyId: number, name: string, rep: string) {
    await api.put(`/api/manufacturing-companies/${companyId}`, { name, technical_representative_name: rep || null });
    qc.invalidateQueries({ queryKey: ["companies"] });
  }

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
        <div className="pk-card-title">Manufacturing Companies</div>
        <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
          The technical representative's name prints on Annexure 6 ("मी .......... या कंपनीचा तांत्रिक प्रतिनिधी") and
          Annexure 5 — leave it blank to print an open line for hand-signing instead.
        </div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Company</th>
              <th>Technical Representative</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(companies.data || []).map((c) => (
              <CompanyRow key={c.id} company={c} onSave={saveRep} />
            ))}
          </tbody>
        </table>
        <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
          <input placeholder="Company name" value={companyName} onChange={(e) => setCompanyName(e.target.value)} style={{ flex: 1 }} />
          <input
            placeholder="Technical representative name"
            value={companyRep}
            onChange={(e) => setCompanyRep(e.target.value)}
            style={{ flex: 1 }}
          />
          <button className="pk-btn secondary" type="button" onClick={addCompany}>
            + Add company
          </button>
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

function CompanyRow({
  company,
  onSave,
}: {
  company: { id: number; name: string; technical_representative_name: string | null };
  onSave: (id: number, name: string, rep: string) => void;
}) {
  const [rep, setRep] = useState(company.technical_representative_name || "");
  return (
    <tr>
      <td>{company.name}</td>
      <td>
        <input value={rep} onChange={(e) => setRep(e.target.value)} style={{ width: "100%" }} />
      </td>
      <td>
        <button className="pk-btn secondary" type="button" onClick={() => onSave(company.id, company.name, rep)}>
          Save
        </button>
      </td>
    </tr>
  );
}
