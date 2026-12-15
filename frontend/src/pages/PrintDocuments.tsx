import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { SchemeFile } from "../api/types";
import { statusBadgeClass } from "../lib/statusBadge";

interface PaperType {
  type: string;
  label: string;
}

// A tile icon per known paper type, across every scheme -- purely
// cosmetic, falls back to a generic document icon for anything new.
const TILE_ICONS: Record<string, string> = {
  "annexure-6": "📐",
  "annexure-5": "✅",
  "annexure-7": "📝",
  "layout-certificate": "📐",
  "moka-inspection": "🔍",
  undertaking: "📝",
  "completion-certificate": "✅",
  "joint-holder-consent": "🤝",
  "tax-invoice": "🧾",
};

// Standalone "Print Documents" tile grid -- the reference app's own
// screen for pulling up any paper for a scheme file directly, without
// having to open the full Farmer Filing wizard and step through to its
// review tab just to print a single annexure (PapersPanel.tsx, reused
// as-is there since that flow still needs its own row layout + inline
// print-language toggle for a file already open). The tile set itself
// is never hardcoded -- PoCRA's Annexure 5/6/7 and PMKSY's own,
// genuinely different Parishishta set are fetched per selected file
// (see app/services/papers.py::available_papers), the same way
// PapersPanel.tsx does for a file already open in the wizard.
export default function PrintDocuments() {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const files = useQuery({
    queryKey: ["print-documents-files", search],
    queryFn: () => api.get<SchemeFile[]>(`/api/scheme-files${search ? `?search=${encodeURIComponent(search)}` : ""}`),
    enabled: search.length > 0,
  });

  const selected = (files.data || []).find((f) => f.id === selectedId) || null;

  const availablePapers = useQuery({
    queryKey: ["print-documents-available", selectedId],
    queryFn: () => api.get<PaperType[]>(`/api/scheme-files/${selectedId}/papers/available`),
    enabled: selectedId != null,
  });

  function openPaper(type: string, query = "") {
    if (!selectedId) return;
    window.open(api.printUrl(`/api/scheme-files/${selectedId}/papers/${type}${query}`), "_blank");
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.printDocuments")}</h1>
      </div>

      <div className="pk-card">
        <input
          className="pk-search"
          style={{ margin: 0 }}
          placeholder={t("printDocuments.searchPlaceholder") || ""}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setSelectedId(null);
          }}
        />
        {search.length > 0 && (
          <table className="pk-table" style={{ marginTop: 12 }}>
            <tbody>
              {(files.data || []).map((f) => (
                <tr
                  key={f.id}
                  onClick={() => setSelectedId(f.id)}
                  style={{ cursor: "pointer", background: selectedId === f.id ? "var(--pk-teal-light)" : undefined }}
                >
                  <td>
                    <b>{f.file_number}</b>
                  </td>
                  <td>
                    <span className={"pk-badge " + statusBadgeClass(f.status)}>{f.status.replace(/_/g, " ")}</span>
                  </td>
                  <td>{f.irrigation_area_ha ?? "-"} ha</td>
                  <td>{f.financial_year}</td>
                </tr>
              ))}
              {files.data?.length === 0 && (
                <tr>
                  <td colSpan={4} style={{ color: "var(--pk-text-muted)" }}>
                    {t("printDocuments.noFiles")}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        )}
      </div>

      {selected && (
        <div className="pk-card">
          <div className="pk-card-title">
            {selected.file_number} — {t("printDocuments.chooseDocument")}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))", gap: 12 }}>
            <button
              type="button"
              className="pk-card"
              style={{ margin: 0, cursor: "pointer", textAlign: "center", padding: "22px 12px", border: "1px solid var(--pk-border)" }}
              onClick={() => openPaper("all", "?tax_invoice_lang=mr")}
            >
              <div style={{ fontSize: 32, marginBottom: 8 }}>📚</div>
              <div style={{ fontWeight: 700, fontSize: 13 }}>{t("printDocuments.allPapers")}</div>
            </button>
            {(availablePapers.data || [])
              .filter((p) => p.type !== "tax-invoice")
              .map((p) => (
                <button
                  key={p.type}
                  type="button"
                  className="pk-card"
                  style={{ margin: 0, cursor: "pointer", textAlign: "center", padding: "22px 12px", border: "1px solid var(--pk-border)" }}
                  onClick={() => openPaper(p.type)}
                >
                  <div style={{ fontSize: 32, marginBottom: 8 }}>{TILE_ICONS[p.type] || "📄"}</div>
                  <div style={{ fontWeight: 700, fontSize: 13 }}>{p.label}</div>
                </button>
              ))}
            <button
              type="button"
              className="pk-card"
              style={{ margin: 0, cursor: "pointer", textAlign: "center", padding: "22px 12px", border: "1px solid var(--pk-border)" }}
              onClick={() => openPaper("tax-invoice", "?lang=mr")}
            >
              <div style={{ fontSize: 32, marginBottom: 8 }}>🧾</div>
              <div style={{ fontWeight: 700, fontSize: 13 }}>{t("printDocuments.taxInvoice")}</div>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
