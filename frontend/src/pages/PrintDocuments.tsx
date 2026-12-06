import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { SchemeFile } from "../api/types";
import { statusBadgeClass } from "../lib/statusBadge";

interface DocTile {
  key: string;
  labelKey: string;
  icon: string;
  path: string;
  query?: string;
}

const TILES: DocTile[] = [
  { key: "all", labelKey: "printDocuments.allPapers", icon: "📚", path: "all" },
  { key: "annexure-6", labelKey: "printDocuments.annexure6", icon: "📐", path: "annexure-6" },
  { key: "annexure-5", labelKey: "printDocuments.annexure5", icon: "✅", path: "annexure-5" },
  { key: "annexure-7", labelKey: "printDocuments.annexure7", icon: "📝", path: "annexure-7" },
  { key: "tax-invoice", labelKey: "printDocuments.taxInvoice", icon: "🧾", path: "tax-invoice", query: "?lang=mr" },
];

// Standalone "Print Documents" tile grid -- the reference app's own
// screen for pulling up any paper for a scheme file directly, without
// having to open the full Farmer Filing wizard and step through to its
// review tab just to print a single annexure (PapersPanel.tsx, reused
// as-is there since that flow still needs its own row layout + inline
// print-language toggle for a file already open).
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

  function openTile(tile: DocTile) {
    if (!selectedId) return;
    window.open(api.printUrl(`/api/scheme-files/${selectedId}/papers/${tile.path}${tile.query || ""}`), "_blank");
  }

  return (
    <div>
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
            {TILES.map((tile) => (
              <button
                key={tile.key}
                type="button"
                className="pk-card"
                style={{
                  margin: 0,
                  cursor: "pointer",
                  textAlign: "center",
                  padding: "22px 12px",
                  border: "1px solid var(--pk-border)",
                }}
                onClick={() => openTile(tile)}
              >
                <div style={{ fontSize: 32, marginBottom: 8 }}>{tile.icon}</div>
                <div style={{ fontWeight: 700, fontSize: 13 }}>{t(tile.labelKey)}</div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
