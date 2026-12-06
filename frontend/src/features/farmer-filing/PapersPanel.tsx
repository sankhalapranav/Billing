import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";

interface PaperType {
  type: string;
  label: string;
}

export function PapersPanel({ schemeFileId, status }: { schemeFileId: number; status?: string }) {
  const { t } = useTranslation();
  const presanctionDone = status != null && status !== "being_prepared";
  // Every government paper is fixed legal text -- Marathi only, no
  // language choice. The Tax Invoice is the shop's own commercial
  // document, so it alone gets a print-language toggle.
  const [invoiceLang, setInvoiceLang] = useState<"mr" | "en">("mr");

  // Which papers actually apply depends on the scheme file's own scheme
  // -- PoCRA's Annexure 5/6/7 and PMKSY's own, genuinely different
  // Parishishta set are not the same documents, so this is never
  // hardcoded (see app/services/papers.py::available_papers).
  const papers = useQuery({
    queryKey: ["papers-available", schemeFileId],
    queryFn: () => api.get<PaperType[]>(`/api/scheme-files/${schemeFileId}/papers/available`),
  });
  const govtPapers = (papers.data || []).filter((p) => p.type !== "tax-invoice");

  function open(path: string, query = "") {
    window.open(api.printUrl(`/api/scheme-files/${schemeFileId}/papers/${path}${query}`), "_blank");
  }

  return (
    <div>
      <div className="pk-card-title">{t("review.papers")}</div>
      {status != null && (
        <div
          className="pk-checklist-item"
          style={
            presanctionDone
              ? { background: "var(--pk-teal-light)", color: "var(--pk-teal-dark)", marginBottom: 10 }
              : { color: "var(--pk-text-muted)", marginBottom: 10 }
          }
        >
          {presanctionDone
            ? "Pre-sanction received — these papers are ready to generate now."
            : "These papers are normally generated once the pre-sanction letter arrives."}
        </div>
      )}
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
      {govtPapers.map((p) => (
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
