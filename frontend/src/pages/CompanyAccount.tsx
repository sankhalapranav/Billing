import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

interface SupplierAccountRow {
  supplier_id: number;
  supplier_name: string;
  total_purchased_paise: number;
  total_paid_paise: number;
  total_debit_notes_paise: number;
  balance_paise: number;
}

interface LedgerEntry {
  date: string;
  type: "purchase" | "payment" | "debit_note";
  reference: string;
  debit_paise: number;
  credit_paise: number;
  balance_paise: number;
}

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

// Company Account -- the reference app's own running account per
// supplier/dealer, mirroring the Farmer Account aging ledger
// (FarmerLedger.tsx) but for the purchase side: purchases (debit)
// against payments made and debit notes raised (both credit), built on
// the existing Purchase/Voucher/CreditDebitNote tables, not a parallel
// store.
export default function CompanyAccount() {
  const { t } = useTranslation();
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const summary = useQuery({
    queryKey: ["company-account-summary"],
    queryFn: () => api.get<SupplierAccountRow[]>("/api/suppliers/account-summary"),
  });

  const ledger = useQuery({
    queryKey: ["company-account-ledger", selectedId],
    queryFn: () => api.get<{ supplier_name: string; entries: LedgerEntry[] }>(`/api/suppliers/${selectedId}/account`),
    enabled: selectedId != null,
  });

  const rows = summary.data || [];

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.companyAccount")}</h1>
      </div>

      <div className="pk-card">
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("companyAccount.supplier")}</th>
              <th>{t("companyAccount.purchased")}</th>
              <th>{t("companyAccount.paid")}</th>
              <th>{t("companyAccount.debitNotes")}</th>
              <th>{t("companyAccount.balance")}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.supplier_id} style={{ background: selectedId === r.supplier_id ? "var(--pk-teal-light)" : undefined }}>
                <td>
                  <b>{r.supplier_name}</b>
                </td>
                <td>₹{rupees(r.total_purchased_paise)}</td>
                <td>₹{rupees(r.total_paid_paise)}</td>
                <td>₹{rupees(r.total_debit_notes_paise)}</td>
                <td style={r.balance_paise > 0 ? { color: "var(--pk-amber)", fontWeight: 700 } : undefined}>
                  ₹{rupees(r.balance_paise)}
                </td>
                <td>
                  <a href="#" onClick={(e) => { e.preventDefault(); setSelectedId(r.supplier_id); }}>
                    {t("companyAccount.viewLedger")}
                  </a>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={6} style={{ color: "var(--pk-text-muted)" }}>
                  {t("companyAccount.none")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {selectedId && ledger.data && (
        <div className="pk-card">
          <div className="pk-card-title">{ledger.data.supplier_name}</div>
          <table className="pk-table">
            <thead>
              <tr>
                <th>{t("vouchers.date")}</th>
                <th>{t("companyAccount.entryType")}</th>
                <th>{t("companyAccount.reference")}</th>
                <th>{t("companyAccount.debit")}</th>
                <th>{t("companyAccount.credit")}</th>
                <th>{t("companyAccount.runningBalance")}</th>
              </tr>
            </thead>
            <tbody>
              {ledger.data.entries.map((e, i) => (
                <tr key={i}>
                  <td>{e.date}</td>
                  <td>{t(`companyAccount.type.${e.type}`)}</td>
                  <td>{e.reference}</td>
                  <td>{e.debit_paise > 0 ? `₹${rupees(e.debit_paise)}` : "-"}</td>
                  <td>{e.credit_paise > 0 ? `₹${rupees(e.credit_paise)}` : "-"}</td>
                  <td>₹{rupees(e.balance_paise)}</td>
                </tr>
              ))}
              {ledger.data.entries.length === 0 && (
                <tr>
                  <td colSpan={6} style={{ color: "var(--pk-text-muted)" }}>
                    {t("companyAccount.noEntries")}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
