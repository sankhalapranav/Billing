import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Voucher } from "../api/types";

// Quick cash-entry screen -- the reference app's own single-purpose Cash
// Voucher form, separate from the full Receipts & Vouchers register
// (Vouchers.tsx) for the common case of just needing to log one cash
// in/out and print the slip, without seeing the whole ledger. Writes to
// the same /api/vouchers table with payment_mode fixed to "Cash".
export default function CashVoucher() {
  const { t } = useTranslation();
  const [voucherType, setVoucherType] = useState<"receipt" | "payment">("payment");
  const [partyName, setPartyName] = useState("");
  const [amount, setAmount] = useState("");
  const [narration, setNarration] = useState("");
  const [error, setError] = useState("");
  const [lastSaved, setLastSaved] = useState<Voucher | null>(null);

  const todaysCash = useQuery({
    queryKey: ["cash-vouchers-today"],
    queryFn: () => api.get<Voucher[]>("/api/vouchers?search="),
  });
  const todaysList = (todaysCash.data || []).filter(
    (v) => v.payment_mode === "Cash" && v.date === new Date().toISOString().slice(0, 10)
  );

  async function submit() {
    setError("");
    const amount_paise = Math.round(parseFloat(amount) * 100);
    if (!partyName || !amount_paise || amount_paise <= 0) return;
    try {
      const created = await api.post<Voucher>(
        "/api/vouchers",
        {
          voucher_type: voucherType,
          date: new Date().toISOString().slice(0, 10),
          party_name: partyName,
          amount_paise,
          payment_mode: "Cash",
          narration: narration || null,
        },
        { queueOffline: true, isCreate: true, label: `Cash voucher: ${partyName}` }
      );
      setLastSaved(created);
      setPartyName("");
      setAmount("");
      setNarration("");
      todaysCash.refetch();
      if (!created.id || created.id > 0) {
        window.open(api.printUrl(`/api/vouchers/${created.id}/print`), "_blank");
      }
    } catch (e: any) {
      setError(e?.message || "Could not save the voucher.");
    }
  }

  function rupees(paise: number) {
    return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("cashVoucher.title")}</h1>
      </div>

      <div className="pk-card">
        <div className="pk-filter-tabs" style={{ marginBottom: 12 }}>
          <button
            type="button"
            className={"pk-filter-tab" + (voucherType === "receipt" ? " active" : "")}
            onClick={() => setVoucherType("receipt")}
          >
            {t("vouchers.receipt")}
          </button>
          <button
            type="button"
            className={"pk-filter-tab" + (voucherType === "payment" ? " active" : "")}
            onClick={() => setVoucherType("payment")}
          >
            {t("vouchers.payment")}
          </button>
        </div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>{t("vouchers.party")}</label>
            <input value={partyName} onChange={(e) => setPartyName(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>{t("vouchers.amount")}</label>
            <input type="number" value={amount} onChange={(e) => setAmount(e.target.value)} />
          </div>
          <div className="pk-field" style={{ gridColumn: "1 / -1" }}>
            <label>{t("vouchers.narration")}</label>
            <input value={narration} onChange={(e) => setNarration(e.target.value)} />
          </div>
        </div>
        {error && <div style={{ color: "var(--pk-rose)", marginTop: 8 }}>{error}</div>}
        <div style={{ marginTop: 10 }}>
          <button className="pk-btn" type="button" onClick={submit}>
            {t("cashVoucher.saveAndPrint")}
          </button>
        </div>
        {lastSaved && (
          <div style={{ marginTop: 10, fontSize: 12.5, color: "var(--pk-text-muted)" }}>
            {t("cashVoucher.lastSaved", { number: lastSaved.voucher_number })}
          </div>
        )}
      </div>

      <div className="pk-card">
        <div className="pk-card-title">{t("cashVoucher.todaysEntries")}</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("vouchers.voucherNo")}</th>
              <th>{t("vouchers.party")}</th>
              <th>{t("vouchers.type")}</th>
              <th>{t("vouchers.amount")}</th>
            </tr>
          </thead>
          <tbody>
            {todaysList.map((v) => (
              <tr key={v.id}>
                <td>{v.voucher_number}</td>
                <td>{v.party_name}</td>
                <td>{t(v.voucher_type === "receipt" ? "vouchers.receipt" : "vouchers.payment")}</td>
                <td>₹{rupees(v.amount_paise)}</td>
              </tr>
            ))}
            {todaysList.length === 0 && (
              <tr>
                <td colSpan={4} style={{ color: "var(--pk-text-muted)" }}>
                  {t("cashVoucher.noneToday")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
