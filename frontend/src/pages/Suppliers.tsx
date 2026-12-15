import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";

export default function Suppliers() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const suppliers = useQuery({ queryKey: ["suppliers"], queryFn: () => api.get<any[]>("/api/suppliers") });
  const [name, setName] = useState("");
  const [mobile, setMobile] = useState("");
  const [gstin, setGstin] = useState("");

  async function add() {
    if (!name) return;
    await api.post("/api/suppliers", { name, mobile, gstin });
    setName("");
    setMobile("");
    setGstin("");
    qc.invalidateQueries({ queryKey: ["suppliers"] });
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.suppliers")}</h1>
      </div>
      <div className="pk-page-summary">{(suppliers.data || []).length} supplier(s)</div>

      <div className="pk-card">
        <div className="pk-card-title">Add supplier</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>Mobile</label>
            <input value={mobile} onChange={(e) => setMobile(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>GSTIN</label>
            <input value={gstin} onChange={(e) => setGstin(e.target.value)} />
          </div>
        </div>
        <button className="pk-btn" style={{ marginTop: 10 }} onClick={add}>
          + Add
        </button>
      </div>
      <div className="pk-card">
        <table className="pk-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Mobile</th>
              <th>GSTIN</th>
            </tr>
          </thead>
          <tbody>
            {(suppliers.data || []).map((s) => (
              <tr key={s.id}>
                <td>{s.name}</td>
                <td>{s.mobile}</td>
                <td>{s.gstin}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
