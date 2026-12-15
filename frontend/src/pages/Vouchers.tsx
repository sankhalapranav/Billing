import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Voucher } from "../api/types";

type FilterKey = "all" | "receipt" | "payment";

// Receipts & Vouchers register -- the reference app's own general-purpose
// cash/bank ledger for money that isn't tied to a specific Invoice or
// Purchase (a farmer's advance, a shop expense, a loan repayment). The
// Cash Voucher screen (CashVoucher.tsx) is a quick-entry front end onto
// this same /api/vouchers table, not a separate store.
export default function Vouchers() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [filter, setFilter] = useState<FilterKey>("all");
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState<"receipt" | "payment" | null>(null);
  const [form, setForm] = useState({ party_name: "", amount: "", payment_mode: "Cash", reference_no: "", narration: "" });
  const [error, setError] = useState("");

  const vouchers = useQuery({
    queryKey: ["vouchers", filter, search],
    queryFn: () =>
      api.get<Voucher[]>(
        `/api/vouchers?${filter !== "all" ? `voucher_type=${filter}&` : ""}${search ? `search=${encodeURIComponent(search)}` : ""}`
      ),
  });

  const rows = vouchers.data || [];
  const counts = useMemo(() => {
    const all = vouchers.data || [];
    return {
      all: all.length,
      receipt: all.filter((v) => v.voucher_type === "receipt").length,
      payment: all.filter((v) => v.voucher_type === "payment").length,
    };
  }, [vouchers.data]);

  async function submit() {
    setError("");
    const amount_paise = Math.round(parseFloat(form.amount) * 100);
    if (!form.party_name || !amount_paise || amount_paise <= 0 || !showForm) return;
    try {
      const created = await api.post<Voucher>(
        "/api/vouchers",
        {
          voucher_type: showForm,
          date: new Date().toISOString().slice(0, 10),
          party_name: form.party_name,
          amount_paise,
          payment_mode: form.payment_mode,
          reference_no: form.reference_no || null,
          narration: form.narration || null,
        },
        { queueOffline: true, isCreate: true, label: `${showForm === "receipt" ? "Receipt" : "Payment"} voucher: ${form.party_name}` }
      );
      setForm({ party_name: "", amount: "", payment_mode: "Cash", reference_no: "", narration: "" });
      setShowForm(null);
      qc.invalidateQueries({ queryKey: ["vouchers"] });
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

  const tabs: { key: FilterKey; labelKey: string; count: number }[] = [
    { key: "all", labelKey: "vouchers.all", count: counts.all },
    { key: "receipt", labelKey: "vouchers.receipts", count: counts.receipt },
    { key: "payment", labelKey: "vouchers.payments", count: counts.payment },
  ];

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.vouchers")}</h1>
      </div>

      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10, marginBottom: 12, flexWrap: "wrap" }}>
          <input
            className="pk-search"
            style={{ margin: 0, maxWidth: 360 }}
            placeholder={t("vouchers.searchPlaceholder") || ""}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button className="pk-btn" type="button" onClick={() => setShowForm("receipt")}>
              + {t("vouchers.newReceipt")}
            </button>
            <button className="pk-btn secondary" type="button" onClick={() => setShowForm("payment")}>
              + {t("vouchers.newPayment")}
            </button>
          </div>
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

      {showForm && (
        <div className="pk-card">
          <div className="pk-card-title">{t(showForm === "receipt" ? "vouchers.newReceipt" : "vouchers.newPayment")}</div>
          <div className="pk-field-grid">
            <div className="pk-field">
              <label>{t("vouchers.party")}</label>
              <input value={form.party_name} onChange={(e) => setForm({ ...form, party_name: e.target.value })} />
            </div>
            <div className="pk-field">
              <label>{t("vouchers.amount")}</label>
              <input type="number" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
            </div>
            <div className="pk-field">
              <label>{t("vouchers.mode")}</label>
              <select value={form.payment_mode} onChange={(e) => setForm({ ...form, payment_mode: e.target.value })}>
                <option value="Cash">Cash</option>
                <option value="Bank Transfer">Bank Transfer</option>
                <option value="UPI">UPI</option>
                <option value="Cheque">Cheque</option>
              </select>
            </div>
            <div className="pk-field">
              <label>{t("vouchers.referenceNo")}</label>
              <input value={form.reference_no} onChange={(e) => setForm({ ...form, reference_no: e.target.value })} />
            </div>
            <div className="pk-field" style={{ gridColumn: "1 / -1" }}>
              <label>{t("vouchers.narration")}</label>
              <input value={form.narration} onChange={(e) => setForm({ ...form, narration: e.target.value })} />
            </div>
          </div>
          {error && <div style={{ color: "var(--pk-rose)", marginTop: 8 }}>{error}</div>}
          <div style={{ marginTop: 10 }}>
            <button className="pk-btn" type="button" onClick={submit}>
              {t("common.save")}
            </button>
            <button className="pk-btn secondary" type="button" style={{ marginLeft: 8 }} onClick={() => setShowForm(null)}>
              {t("common.cancel")}
            </button>
          </div>
        </div>
      )}

      <div className="pk-card">
        <table className="pk-table">
          <thead>
            <tr>
              <th>{t("vouchers.voucherNo")}</th>
              <th>{t("vouchers.date")}</th>
              <th>{t("vouchers.party")}</th>
              <th>{t("vouchers.type")}</th>
              <th>{t("vouchers.mode")}</th>
              <th>{t("vouchers.amount")}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((v) => (
              <tr key={v.id}>
                <td>
                  <b>{v.voucher_number}</b>
                </td>
                <td>{v.date}</td>
                <td>{v.party_name}</td>
                <td>
                  <span
                    className="pk-badge"
                    style={
                      v.voucher_type === "receipt"
                        ? { background: "var(--pk-teal-light)", color: "var(--pk-teal-dark)" }
                        : { background: "var(--pk-rose-light)", color: "var(--pk-rose)" }
                    }
                  >
                    {t(v.voucher_type === "receipt" ? "vouchers.receipt" : "vouchers.payment")}
                  </span>
                </td>
                <td>{v.payment_mode}</td>
                <td>₹{rupees(v.amount_paise)}</td>
                <td>
                  <a href="#" onClick={(e) => { e.preventDefault(); window.open(api.printUrl(`/api/vouchers/${v.id}/print`), "_blank"); }}>
                    {t("common.print")}
                  </a>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={7} style={{ color: "var(--pk-text-muted)" }}>
                  {t("vouchers.none")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
