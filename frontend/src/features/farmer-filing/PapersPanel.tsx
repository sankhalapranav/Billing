import { useTranslation } from "react-i18next";
import { api } from "../../api/client";

const PAPERS = [
  { type: "annexure-6", label: "Annexure 6 — Layout design and certificate" },
  { type: "annexure-5", label: "Annexure 5 — Work completion certificate" },
  { type: "annexure-7", label: "Annexure 7 — Undertaking" },
  { type: "tax-invoice", label: "Tax Invoice" },
];

export function PapersPanel({ schemeFileId }: { schemeFileId: number }) {
  const { t } = useTranslation();

  function open(path: string) {
    window.open(api.printUrl(`/api/scheme-files/${schemeFileId}/papers/${path}`), "_blank");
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
        <button className="pk-btn" type="button" onClick={() => open("all")}>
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
    </div>
  );
}
