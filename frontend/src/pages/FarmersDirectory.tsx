import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";

interface FarmerDirectoryRow {
  id: number;
  name: string;
  mobile: string | null;
  farmer_identity_number: string | null;
  village: string | null;
  taluka: string | null;
  district: string | null;
  quotation_count: number;
  invoice_count: number;
  document_count: number;
  has_quotation: boolean;
  has_invoice: boolean;
}

type FilterKey = "all" | "quoted" | "billed" | "quoteOnly";

// Farmer-centric list -- matches the reference app's own शेतकरी यादी
// screen (filter tabs by quotation/billing status, a document badge per
// row), separate from FarmerFilingList.tsx's scheme-file-centric list:
// a farmer can exist here with no filing at all yet (e.g. a quick
// quotation never turned into a case), which that page would never show.
export default function FarmersDirectory() {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<FilterKey>("all");

  const farmers = useQuery({
    queryKey: ["farmers-directory", search],
    queryFn: () =>
      api.get<FarmerDirectoryRow[]>(`/api/farmers/directory${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  });

  const rows = farmers.data || [];
  const counts = useMemo(() => {
    const data = farmers.data || [];
    return {
      all: data.length,
      quoted: data.filter((r) => r.has_quotation).length,
      billed: data.filter((r) => r.has_invoice).length,
      quoteOnly: data.filter((r) => r.has_quotation && !r.has_invoice).length,
    };
  }, [farmers.data]);

  const filtered = rows.filter((r) => {
    if (filter === "quoted") return r.has_quotation;
    if (filter === "billed") return r.has_invoice;
    if (filter === "quoteOnly") return r.has_quotation && !r.has_invoice;
    return true;
  });

  const tabs: { key: FilterKey; labelKey: string; count: number }[] = [
    { key: "all", labelKey: "farmersDirectory.all", count: counts.all },
    { key: "quoted", labelKey: "farmersDirectory.quoted", count: counts.quoted },
    { key: "billed", labelKey: "farmersDirectory.billed", count: counts.billed },
    { key: "quoteOnly", labelKey: "farmersDirectory.quoteOnly", count: counts.quoteOnly },
  ];

  return (
    <div>
      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10, marginBottom: 12 }}>
          <input
            className="pk-search"
            style={{ margin: 0, maxWidth: 420 }}
            placeholder={t("farmersDirectory.searchPlaceholder") || ""}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Link className="pk-btn" to="/farmer-filing/new">
            + {t("farmersDirectory.newFarmer")}
          </Link>
        </div>

        <div className="pk-filter-tabs">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              type="button"
              className={"pk-filter-tab" + (filter === tab.key ? " active" : "")}
              onClick={() => setFilter(tab.key)}
            >
              {t(tab.labelKey)} <span className="pk-filter-tab-count">{tab.count}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="pk-card">
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("farmersDirectory.name")}</th>
              <th>{t("farmersDirectory.village")}</th>
              <th>{t("farmersDirectory.taluka")}</th>
              <th>{t("farmersDirectory.district")}</th>
              <th>{t("farmersDirectory.mobile")}</th>
              <th>{t("farmersDirectory.farmerId")}</th>
              <th>{t("farmersDirectory.documents")}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {filtered.map((f) => (
              <tr key={f.id}>
                <td>
                  <b>{f.name}</b>
                  {f.document_count === 0 && (
                    <span className="pk-badge-soft" style={{ marginLeft: 8 }}>
                      {t("farmersDirectory.noDocuments")}
                    </span>
                  )}
                </td>
                <td>{f.village ?? "-"}</td>
                <td>{f.taluka ?? "-"}</td>
                <td>{f.district ?? "-"}</td>
                <td>{f.mobile ?? "-"}</td>
                <td>{f.farmer_identity_number ?? "-"}</td>
                <td>
                  {f.invoice_count > 0 ? (
                    <span className="pk-badge" style={{ background: "var(--pk-teal-light)", color: "var(--pk-teal-dark)" }}>
                      {t("farmersDirectory.bills", { count: f.invoice_count })}
                    </span>
                  ) : f.quotation_count > 0 ? (
                    <span className="pk-badge-soft">{t("farmersDirectory.quotationOnlyBadge")}</span>
                  ) : (
                    <span style={{ color: "var(--pk-text-muted)" }}>-</span>
                  )}
                </td>
                <td>
                  <Link to={`/search?q=${encodeURIComponent(f.name)}`}>{t("common.open")}</Link>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={8} style={{ color: "var(--pk-text-muted)" }}>
                  {t("farmersDirectory.none")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
        <div style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: 8 }}>
          {t("farmersDirectory.total", { count: filtered.length })}
        </div>
      </div>
    </div>
  );
}
