import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../../api/client";

const PAPERS = [
  { type: "annexure-6", label: "Annexure 6 — Layout design and certificate" },
  { type: "annexure-5", label: "Annexure 5 — Work completion certificate" },
  { type: "annexure-7", label: "Annexure 7 — Undertaking" },
];

export function PapersPanel({ schemeFileId }: { schemeFileId: number }) {
  const { t } = useTranslation();
  // Annexure 5/6/7 are fixed government legal text -- Marathi only, no
  // language choice. The Tax Invoice is the shop's own commercial
  // document, so it alone gets a print-language toggle.
  const [invoiceLang, setInvoiceLang] = useState<"mr" | "en">("mr");

  function open(path: string, query = "") {
    window.open(api.printUrl(`/api/scheme-files/${schemeFileId}/papers/${path}${query}`), "_blank");
  }

  return (
    <div>
      <div className="pk-card-title">{t("review.papers")}</div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          padding: "10px 0",
          borderBottom: "1px solid var(--pk-border)",
        }}
      >
        <b>All papers — one document</b>
        <button className="pk-btn" type="button" onClick={() => open("all", `?tax_invoice_lang=${invoiceLang}`)}>
          {t("common.preview")} / {t("common.print")}
        </button>
      </div>
      {PAPERS.map((p) => (
        <div
          key={p.type}
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "10px 0",
            borderBottom: "1px solid var(--pk-border)",
          }}
        >
          <span>{p.label}</span>
          <button className="pk-btn secondary" type="button" onClick={() => open(p.type)}>
            {t("common.preview")} / {t("common.print")}
          </button>
        </div>
      ))}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          padding: "10px 0",
          borderBottom: "1px solid var(--pk-border)",
        }}
      >
        <span>Tax Invoice</span>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <select value={invoiceLang} onChange={(e) => setInvoiceLang(e.target.value as "mr" | "en")}>
            <option value="mr">मराठी</option>
            <option value="en">English</option>
          </select>
          <button className="pk-btn secondary" type="button" onClick={() => open("tax-invoice", `?lang=${invoiceLang}`)}>
            {t("common.preview")} / {t("common.print")}
          </button>
        </div>
      </div>
    </div>
  );
}
