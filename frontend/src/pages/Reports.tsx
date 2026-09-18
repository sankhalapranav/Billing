import { api } from "../api/client";

const REPORTS = [
  { key: "sales", label: "Sales" },
  { key: "purchase", label: "Purchase" },
  { key: "stock", label: "Stock" },
  { key: "farmers", label: "Farmers" },
  { key: "quotations", label: "Quotations" },
];

export default function Reports() {
  return (
    <div className="pk-card">
      <div className="pk-card-title">Reports</div>
      {REPORTS.map((r) => (
        <div key={r.key} style={{ display: "flex", justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid var(--pk-border)" }}>
          <span>{r.label}</span>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="pk-btn secondary" onClick={() => window.open(api.printUrl(`/api/reports/${r.key}?format=csv`), "_blank")}>
              CSV
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
