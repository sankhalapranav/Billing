import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";

interface LedgerRow {
  farmer_id: number;
  farmer_name: string;
  village: string | null;
  mobile: string | null;
  bill_count: number;
  total_billed_paise: number;
  received_paise: number;
  balance_paise: number;
  last_activity_date: string;
  bucket_0_30_paise: number;
  bucket_31_60_paise: number;
  bucket_61_plus_paise: number;
}

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

// Farmer-centric aging ledger -- the reference app's own शेतकरी खाते
// screen: totals + 0-30/31-60/61+ buckets per farmer, built on
// Invoice.total_paise/paid_paise/balance_paise (real tracked fields,
// now actually updated by the Payment endpoint) rather than a parallel
// store of its own.
export default function FarmerLedger() {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");

  const ledger = useQuery({
    queryKey: ["farmer-ledger"],
    queryFn: () => api.get<LedgerRow[]>("/api/farmers/ledger"),
  });

  const filtered = useMemo(() => {
    const data = ledger.data || [];
    if (!search) return data;
    const q = search.toLowerCase();
    return data.filter(
      (r) => r.farmer_name.toLowerCase().includes(q) || (r.mobile ?? "").includes(q) || (r.village ?? "").toLowerCase().includes(q)
    );
  }, [ledger.data, search]);

  const totals = useMemo(
    () =>
      (ledger.data || []).reduce(
        (acc, r) => ({
          billed: acc.billed + r.total_billed_paise,
          received: acc.received + r.received_paise,
          balance: acc.balance + r.balance_paise,
          b0: acc.b0 + r.bucket_0_30_paise,
          b31: acc.b31 + r.bucket_31_60_paise,
          b61: acc.b61 + r.bucket_61_plus_paise,
        }),
        { billed: 0, received: 0, balance: 0, b0: 0, b31: 0, b61: 0 }
      ),
    [ledger.data]
  );

  const tiles: { labelKey: string; value: number; variant: string }[] = [
    { labelKey: "farmerLedger.totalBilled", value: totals.billed, variant: "blue" },
    { labelKey: "farmerLedger.received", value: totals.received, variant: "teal" },
    { labelKey: "farmerLedger.balance", value: totals.balance, variant: "amber" },
    { labelKey: "farmerLedger.bucket0to30", value: totals.b0, variant: "violet" },
    { labelKey: "farmerLedger.bucket31to60", value: totals.b31, variant: "rose" },
    { labelKey: "farmerLedger.bucket61plus", value: totals.b61, variant: "amber" },
  ];

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.farmerLedger")}</h1>
      </div>
      <div className="pk-page-summary">
        {t("farmerLedger.balance")}: <b>₹{rupees(totals.balance)}</b>
      </div>

      <div className="pk-stat-grid">
        {tiles.map((tile) => (
          <div key={tile.labelKey} className={`pk-stat-card pk-stat-card--${tile.variant}`}>
            <div className="pk-stat-label">{t(tile.labelKey)}</div>
            <div className="pk-stat-value">₹{rupees(tile.value)}</div>
          </div>
        ))}
      </div>

      <div className="pk-card">
        <input
          className="pk-search"
          style={{ margin: 0, maxWidth: 420, marginBottom: 12 }}
          placeholder={t("farmerLedger.searchPlaceholder") || ""}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("farmerLedger.farmer")}</th>
              <th>{t("farmerLedger.village")}</th>
              <th>{t("farmerLedger.mobile")}</th>
              <th>{t("farmerLedger.bills")}</th>
              <th>{t("farmerLedger.totalBilled")}</th>
              <th>{t("farmerLedger.received")}</th>
              <th>{t("farmerLedger.balance")}</th>
              <th>{t("farmerLedger.bucket0to30")}</th>
              <th>{t("farmerLedger.bucket31to60")}</th>
              <th>{t("farmerLedger.bucket61plus")}</th>
              <th>{t("farmerLedger.lastActivity")}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <tr key={r.farmer_id}>
                <td>
                  <b>{r.farmer_name}</b>
                </td>
                <td>{r.village ?? "-"}</td>
                <td>{r.mobile ?? "-"}</td>
                <td>{r.bill_count}</td>
                <td>₹{rupees(r.total_billed_paise)}</td>
                <td>₹{rupees(r.received_paise)}</td>
                <td style={r.balance_paise > 0 ? { color: "var(--pk-amber)", fontWeight: 700 } : undefined}>
                  ₹{rupees(r.balance_paise)}
                </td>
                <td>{r.bucket_0_30_paise > 0 ? `₹${rupees(r.bucket_0_30_paise)}` : "-"}</td>
                <td>{r.bucket_31_60_paise > 0 ? `₹${rupees(r.bucket_31_60_paise)}` : "-"}</td>
                <td style={r.bucket_61_plus_paise > 0 ? { color: "var(--pk-rose)", fontWeight: 700 } : undefined}>
                  {r.bucket_61_plus_paise > 0 ? `₹${rupees(r.bucket_61_plus_paise)}` : "-"}
                </td>
                <td>{r.last_activity_date}</td>
                <td>
                  <Link to={`/search?q=${encodeURIComponent(r.farmer_name)}`}>{t("common.open")}</Link>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={12} style={{ color: "var(--pk-text-muted)" }}>
                  {t("farmerLedger.none")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
