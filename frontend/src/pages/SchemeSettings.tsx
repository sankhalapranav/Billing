import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { GovtRecordLink, ManufacturingCompany, Scheme } from "../api/types";

export default function SchemeSettings() {
  const qc = useQueryClient();
  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<Scheme[]>("/api/schemes") });
  const [schemeId, setSchemeId] = useState<number | null>(null);
  const selectedScheme = (schemes.data || []).find((s) => s.id === schemeId) || (schemes.data || []).find((s) => s.is_built);
  const settings = useQuery({
    queryKey: ["scheme-settings", selectedScheme?.id],
    queryFn: () => api.get<any>(`/api/schemes/${selectedScheme!.id}/settings`),
    enabled: !!selectedScheme,
  });
  const rates = useQuery({
    queryKey: ["subsidy-rates", selectedScheme?.id],
    queryFn: () => api.get<any[]>(`/api/schemes/${selectedScheme!.id}/subsidy-rates`),
    enabled: !!selectedScheme,
  });
  const govtLinks = useQuery({ queryKey: ["govt-links"], queryFn: () => api.get<GovtRecordLink[]>("/api/govt-record-links") });
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api.get<ManufacturingCompany[]>("/api/manufacturing-companies") });
  const [companyName, setCompanyName] = useState("");
  const [companyRep, setCompanyRep] = useState("");
  const [showAddRate, setShowAddRate] = useState(false);

  async function addCompany() {
    if (!companyName.trim()) return;
    await api.post("/api/manufacturing-companies", { name: companyName, technical_representative_name: companyRep || null });
    setCompanyName("");
    setCompanyRep("");
    qc.invalidateQueries({ queryKey: ["companies"] });
  }

  async function saveCompany(company: ManufacturingCompany) {
    await api.put(`/api/manufacturing-companies/${company.id}`, {
      name: company.name,
      technical_representative_name: company.technical_representative_name || null,
      layout_prepared_by: company.layout_prepared_by || null,
      mobile: company.mobile || null,
      cml_pipe: company.cml_pipe || null,
      cml_sub_main_line: company.cml_sub_main_line || null,
      cml_lateral: company.cml_lateral || null,
      cml_filter: company.cml_filter || null,
      cml_sand_filter: company.cml_sand_filter || null,
      gstin: company.gstin || null,
      address: company.address || null,
    });
    qc.invalidateQueries({ queryKey: ["companies"] });
  }

  async function deleteCompany(company: ManufacturingCompany) {
    if (!window.confirm(`Delete "${company.name}"? This can't be undone.`)) return;
    try {
      await api.delete(`/api/manufacturing-companies/${company.id}`);
      qc.invalidateQueries({ queryKey: ["companies"] });
    } catch (e: any) {
      alert(e?.message || "Couldn't delete this company.");
    }
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>Scheme Settings</h1>
      </div>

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
          Annexure 5 — leave it blank to print an open line for hand-signing instead. The Pipe/Lateral/Filter CML
          numbers, when on file, suggest themselves into a BOQ row's CML No. once a matching product is linked —
          never overwriting one already typed. Sub Main Line and Sand Filter CML numbers are recorded here for
          reference (the company's own certificate for that product line) but aren't auto-suggested yet, since
          the material list doesn't currently distinguish a submain run or a sand filter from the main line /
          plain filter it's grouped with.
        </div>
        <div style={{ overflowX: "auto" }}>
          <table className="pk-table">
            <thead>
              <tr>
                <th>Company</th>
                <th>Technical Representative</th>
                <th>Layout Prepared By</th>
                <th>Mobile</th>
                <th>CML — Pipe</th>
                <th>CML — Sub Main Line</th>
                <th>CML — Lateral</th>
                <th>CML — Filter</th>
                <th>CML — Sand Filter</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {(companies.data || []).map((c) => (
                <CompanyRow key={c.id} company={c} onSave={saveCompany} onDelete={deleteCompany} />
              ))}
            </tbody>
          </table>
        </div>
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
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
          <div className="pk-card-title" style={{ margin: 0 }}>
            Subsidy Rates — what the department pays
          </div>
          <select
            value={selectedScheme?.id ?? ""}
            onChange={(e) => setSchemeId(e.target.value ? Number(e.target.value) : null)}
            style={{ width: 260 }}
          >
            {(schemes.data || []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name_en} ({s.code})
              </option>
            ))}
          </select>
        </div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Revision</th>
              <th>SC/ST</th>
              <th>Small (≤2 ha)</th>
              <th>Others (&gt;2 ha)</th>
              <th>Effective from</th>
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
                <td>{r.effective_from}</td>
                <td>{r.is_active && <span className="pk-badge">IN USE</span>}</td>
              </tr>
            ))}
            {rates.data?.length === 0 && (
              <tr>
                <td colSpan={6} style={{ color: "var(--pk-text-muted)" }}>
                  No rate on file yet for this scheme — the operator enters the subsidy % by hand on each
                  quotation until a verified one is added here.
                </td>
              </tr>
            )}
          </tbody>
        </table>
        <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 8 }}>
          Each file keeps the revision it was claimed under, so an old folder still prints the figures the
          department was given. Rates are added, never edited — adding a new one below retires the current one.
          Only enter a rate you've confirmed against the department's own current notification; a wrong figure is
          worse than none.
        </div>
        {selectedScheme && (
          <>
            <button className="pk-btn secondary" type="button" onClick={() => setShowAddRate((v) => !v)} style={{ marginTop: 10 }}>
              + Add subsidy rate
            </button>
            {showAddRate && (
              <AddSubsidyRateForm
                schemeId={selectedScheme.id}
                onSaved={() => {
                  setShowAddRate(false);
                  qc.invalidateQueries({ queryKey: ["subsidy-rates", selectedScheme.id] });
                }}
              />
            )}
          </>
        )}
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

function AddSubsidyRateForm({ schemeId, onSaved }: { schemeId: number; onSaved: () => void }) {
  const [revisionLabel, setRevisionLabel] = useState("");
  const [scStPct, setScStPct] = useState("");
  const [smallFarmerPct, setSmallFarmerPct] = useState("");
  const [otherPct, setOtherPct] = useState("");
  const [threshold, setThreshold] = useState("2.0");
  const [effectiveFrom, setEffectiveFrom] = useState(new Date().toISOString().slice(0, 10));
  const [saving, setSaving] = useState(false);

  const canSave = revisionLabel.trim() && scStPct !== "" && smallFarmerPct !== "" && otherPct !== "";

  async function save() {
    if (!canSave) return;
    setSaving(true);
    try {
      await api.post(`/api/schemes/${schemeId}/subsidy-rates`, {
        revision_label: revisionLabel,
        sc_st_pct: Number(scStPct),
        small_farmer_pct: Number(smallFarmerPct),
        other_pct: Number(otherPct),
        small_farmer_threshold_ha: Number(threshold),
        effective_from: effectiveFrom,
      });
      onSaved();
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={{ marginTop: 10, borderTop: "1px solid var(--pk-border)", paddingTop: 10 }}>
      <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginBottom: 8 }}>
        Enter the exact percentages from the department's own current notification — this form doesn't look
        anything up or suggest a number.
      </div>
      <div className="pk-field-grid">
        <div className="pk-field">
          <label>Revision label</label>
          <input placeholder="e.g. 2026-06" value={revisionLabel} onChange={(e) => setRevisionLabel(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Effective from</label>
          <input type="date" value={effectiveFrom} onChange={(e) => setEffectiveFrom(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>SC/ST %</label>
          <input type="number" value={scStPct} onChange={(e) => setScStPct(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Small farmer (≤ threshold) %</label>
          <input type="number" value={smallFarmerPct} onChange={(e) => setSmallFarmerPct(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Other farmer %</label>
          <input type="number" value={otherPct} onChange={(e) => setOtherPct(e.target.value)} />
        </div>
        <div className="pk-field">
          <label>Small farmer threshold (ha)</label>
          <input type="number" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
        </div>
      </div>
      <button className="pk-btn" type="button" onClick={save} disabled={!canSave || saving} style={{ marginTop: 8 }}>
        {saving ? "Saving..." : "Save rate"}
      </button>
    </div>
  );
}

function CompanyRow({
  company,
  onSave,
  onDelete,
}: {
  company: ManufacturingCompany;
  onSave: (company: ManufacturingCompany) => void;
  onDelete: (company: ManufacturingCompany) => void;
}) {
  const [rep, setRep] = useState(company.technical_representative_name || "");
  const [layoutBy, setLayoutBy] = useState(company.layout_prepared_by || "");
  const [mobile, setMobile] = useState(company.mobile || "");
  const [cmlPipe, setCmlPipe] = useState(company.cml_pipe || "");
  const [cmlSubMain, setCmlSubMain] = useState(company.cml_sub_main_line || "");
  const [cmlLateral, setCmlLateral] = useState(company.cml_lateral || "");
  const [cmlFilter, setCmlFilter] = useState(company.cml_filter || "");
  const [cmlSandFilter, setCmlSandFilter] = useState(company.cml_sand_filter || "");
  return (
    <tr>
      <td>{company.name}</td>
      <td>
        <input value={rep} onChange={(e) => setRep(e.target.value)} style={{ width: 140 }} />
      </td>
      <td>
        <input value={layoutBy} onChange={(e) => setLayoutBy(e.target.value)} style={{ width: 140 }} />
      </td>
      <td>
        <input value={mobile} onChange={(e) => setMobile(e.target.value)} style={{ width: 110 }} />
      </td>
      <td>
        <input value={cmlPipe} onChange={(e) => setCmlPipe(e.target.value)} style={{ width: 100 }} />
      </td>
      <td>
        <input value={cmlSubMain} onChange={(e) => setCmlSubMain(e.target.value)} style={{ width: 100 }} />
      </td>
      <td>
        <input value={cmlLateral} onChange={(e) => setCmlLateral(e.target.value)} style={{ width: 100 }} />
      </td>
      <td>
        <input value={cmlFilter} onChange={(e) => setCmlFilter(e.target.value)} style={{ width: 100 }} />
      </td>
      <td>
        <input value={cmlSandFilter} onChange={(e) => setCmlSandFilter(e.target.value)} style={{ width: 100 }} />
      </td>
      <td style={{ display: "flex", gap: 6 }}>
        <button
          className="pk-btn secondary"
          type="button"
          onClick={() =>
            onSave({
              ...company,
              technical_representative_name: rep,
              layout_prepared_by: layoutBy,
              mobile,
              cml_pipe: cmlPipe,
              cml_sub_main_line: cmlSubMain,
              cml_lateral: cmlLateral,
              cml_filter: cmlFilter,
              cml_sand_filter: cmlSandFilter,
            })
          }
        >
          Save
        </button>
        <button className="pk-btn secondary" type="button" onClick={() => onDelete(company)}>
          Delete
        </button>
      </td>
    </tr>
  );
}
