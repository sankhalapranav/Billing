import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";

type Company = { id: number; name: string };

// The Purchase/Sales/Stock Book registers are all keyed off an
// Authorised Manufacturing Company, and on a fresh install (or after
// removing the old demo Jain Irrigation/Finolex Plasson seed rows) that
// list starts empty. Before this component existed, an empty list left
// the operator stuck: the dropdown showed nothing but a disabled-button
// hint to "go add one in Scheme Settings", so a dealer trying to record
// their first purchase found the whole page unusable with no visible
// way forward on the page itself. This puts a quick "add a company"
// form right next to the picker so a first bill can be entered
// immediately, without leaving the page or knowing Settings exists.
export function CompanyPicker({
  companies,
  value,
  onChange,
}: {
  companies: Company[];
  value: number | "";
  onChange: (id: number | "") => void;
}) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [showAdd, setShowAdd] = useState(companies.length === 0);
  const [name, setName] = useState("");

  const addCompany = useMutation({
    mutationFn: (name: string) => api.post<Company>("/api/manufacturing-companies", { name }),
    onSuccess: (created) => {
      qc.invalidateQueries({ queryKey: ["companies"] });
      onChange(created.id);
      setName("");
      setShowAdd(false);
    },
  });

  return (
    <div className="pk-field">
      <label>{t("common.authorisedCompany")}</label>
      <div style={{ display: "flex", gap: 6 }}>
        <select value={value} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : "")}>
          <option value="">{companies.length ? t("common.selectCompany") : t("common.noCompaniesYet")}</option>
          {companies.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <button className="pk-btn secondary" type="button" onClick={() => setShowAdd((v) => !v)}>
          {t("common.addCompany")}
        </button>
      </div>
      {showAdd && (
        <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
          <input
            placeholder={t("common.companyName")}
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && name.trim()) addCompany.mutate(name.trim());
            }}
          />
          <button
            className="pk-btn"
            type="button"
            disabled={!name.trim() || addCompany.isPending}
            onClick={() => addCompany.mutate(name.trim())}
          >
            {addCompany.isPending ? t("common.saving") : t("common.save")}
          </button>
        </div>
      )}
      {addCompany.isError && (
        <div style={{ color: "var(--pk-danger)", fontSize: 11.5, marginTop: 4 }}>{(addCompany.error as Error).message}</div>
      )}
    </div>
  );
}
