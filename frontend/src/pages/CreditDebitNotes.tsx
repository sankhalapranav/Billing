import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Invoice } from "../api/types";

type FilterKey = "all" | "credit" | "debit";

interface NoteItem {
  description: string;
  quantity: string;
  unit: string;
  rate: string;
}

interface Note {
  id: number;
  note_number: string;
  note_type: "credit" | "debit";
  date: string;
  party_name: string;
  reason: string | null;
  total_paise: number;
}

const BLANK_ITEM: NoteItem = { description: "", quantity: "1", unit: "No.", rate: "" };

// Credit Notes (against a farmer's Invoice -- a sales return or billing
// correction, which actually reduces that invoice's balance the same
// way a payment does) and Debit Notes (against a supplier, a purchase
// return -- read by the Company Account ledger, not applied here).
export default function CreditDebitNotes() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [filter, setFilter] = useState<FilterKey>("all");
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState<"credit" | "debit" | null>(null);

  const [invoiceSearch, setInvoiceSearch] = useState("");
  const [invoiceId, setInvoiceId] = useState<number | null>(null);
  const [partyName, setPartyName] = useState("");
  const [reason, setReason] = useState("");
  const [items, setItems] = useState<NoteItem[]>([{ ...BLANK_ITEM }]);
  const [error, setError] = useState("");

  const notes = useQuery({
    queryKey: ["credit-debit-notes", filter, search],
    queryFn: () =>
      api.get<Note[]>(
        `/api/credit-debit-notes?${filter !== "all" ? `note_type=${filter}&` : ""}${search ? `search=${encodeURIComponent(search)}` : ""}`
      ),
  });

  const invoiceResults = useQuery({
    queryKey: ["cdn-invoice-search", invoiceSearch],
    queryFn: () => api.get<Invoice[]>(`/api/invoices?search=${encodeURIComponent(invoiceSearch)}`),
    enabled: showForm === "credit" && invoiceSearch.length > 0,
  });

  const rows = notes.data || [];
  const counts = useMemo(() => {
    const all = notes.data || [];
    return { all: all.length, credit: all.filter((n) => n.note_type === "credit").length, debit: all.filter((n) => n.note_type === "debit").length };
  }, [notes.data]);

  function openForm(type: "credit" | "debit") {
    setShowForm(type);
    setInvoiceId(null);
    setInvoiceSearch("");
    setPartyName("");
    setReason("");
    setItems([{ ...BLANK_ITEM }]);
    setError("");
  }

  function updateItem(i: number, patch: Partial<NoteItem>) {
    setItems((prev) => prev.map((it, idx) => (idx === i ? { ...it, ...patch } : it)));
  }

  const total = items.reduce((sum, it) => sum + (parseFloat(it.quantity) || 0) * (parseFloat(it.rate) || 0), 0);

  async function submit() {
    setError("");
    if (!showForm || !partyName) return;
    const payloadItems = items
      .filter((it) => it.description && it.rate)
      .map((it) => ({
        description: it.description,
        quantity: parseFloat(it.quantity) || 1,
        unit: it.unit,
        rate_paise: Math.round(parseFloat(it.rate) * 100),
      }));
    if (payloadItems.length === 0) {
      setError(t("creditDebitNotes.needItem") || "Add at least one item.");
      return;
    }
    try {
      const created = await api.post<Note>("/api/credit-debit-notes", {
        note_type: showForm,
        date: new Date().toISOString().slice(0, 10),
        invoice_id: showForm === "credit" ? invoiceId : null,
        party_name: partyName,
        reason: reason || null,
        items: payloadItems,
      });
      setShowForm(null);
      qc.invalidateQueries({ queryKey: ["credit-debit-notes"] });
      window.open(api.printUrl(`/api/credit-debit-notes/${created.id}/print`), "_blank");
    } catch (e: any) {
      setError(e?.message || "Could not save the note.");
    }
  }

  function rupees(paise: number) {
    return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
  }

  const tabs: { key: FilterKey; labelKey: string; count: number }[] = [
    { key: "all", labelKey: "creditDebitNotes.all", count: counts.all },
    { key: "credit", labelKey: "creditDebitNotes.creditNotes", count: counts.credit },
    { key: "debit", labelKey: "creditDebitNotes.debitNotes", count: counts.debit },
  ];

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.creditDebitNotes")}</h1>
      </div>

      <div className="pk-card">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10, marginBottom: 12, flexWrap: "wrap" }}>
          <input
            className="pk-search"
            style={{ margin: 0, maxWidth: 360 }}
            placeholder={t("creditDebitNotes.searchPlaceholder") || ""}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button className="pk-btn" type="button" onClick={() => openForm("credit")}>
              + {t("creditDebitNotes.newCredit")}
            </button>
            <button className="pk-btn secondary" type="button" onClick={() => openForm("debit")}>
              + {t("creditDebitNotes.newDebit")}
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
          <div className="pk-card-title">{t(showForm === "credit" ? "creditDebitNotes.newCredit" : "creditDebitNotes.newDebit")}</div>

          {showForm === "credit" && (
            <div className="pk-field" style={{ marginBottom: 12 }}>
              <label>{t("creditDebitNotes.findInvoice")}</label>
              <input
                value={invoiceSearch}
                onChange={(e) => {
                  setInvoiceSearch(e.target.value);
                  setInvoiceId(null);
                }}
                placeholder={t("creditDebitNotes.findInvoicePlaceholder") || ""}
              />
              {invoiceSearch && (invoiceResults.data || []).length > 0 && (
                <div style={{ border: "1px solid var(--pk-border)", borderRadius: 8, marginTop: 6, maxHeight: 160, overflowY: "auto" }}>
                  {(invoiceResults.data || []).map((inv) => (
                    <div
                      key={inv.id}
                      onClick={async () => {
                        setInvoiceId(inv.id);
                        const farmer = await api.get<{ name: string }>(`/api/farmers/${inv.farmer_id}`);
                        setPartyName(farmer.name);
                      }}
                      style={{
                        padding: "8px 10px",
                        cursor: "pointer",
                        background: invoiceId === inv.id ? "var(--pk-teal-light)" : undefined,
                        borderBottom: "1px solid var(--pk-border)",
                      }}
                    >
                      <b>{inv.invoice_number}</b> — {t("creditDebitNotes.balance")}: ₹{rupees(inv.balance_paise)}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="pk-field-grid">
            <div className="pk-field">
              <label>{t("vouchers.party")}</label>
              <input value={partyName} onChange={(e) => setPartyName(e.target.value)} />
            </div>
            <div className="pk-field" style={{ gridColumn: "1 / -1" }}>
              <label>{t("creditDebitNotes.reason")}</label>
              <input value={reason} onChange={(e) => setReason(e.target.value)} />
            </div>
          </div>

          <table className="pk-table" style={{ marginTop: 12 }}>
            <thead>
              <tr>
                <th>{t("creditDebitNotes.description")}</th>
                <th>{t("creditDebitNotes.qty")}</th>
                <th>{t("creditDebitNotes.unit")}</th>
                <th>{t("creditDebitNotes.rate")}</th>
                <th>{t("creditDebitNotes.amount")}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((it, i) => (
                <tr key={i}>
                  <td>
                    <input value={it.description} onChange={(e) => updateItem(i, { description: e.target.value })} />
                  </td>
                  <td>
                    <input type="number" style={{ width: 70 }} value={it.quantity} onChange={(e) => updateItem(i, { quantity: e.target.value })} />
                  </td>
                  <td>
                    <input style={{ width: 70 }} value={it.unit} onChange={(e) => updateItem(i, { unit: e.target.value })} />
                  </td>
                  <td>
                    <input type="number" style={{ width: 90 }} value={it.rate} onChange={(e) => updateItem(i, { rate: e.target.value })} />
                  </td>
                  <td>₹{((parseFloat(it.quantity) || 0) * (parseFloat(it.rate) || 0)).toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <button className="pk-btn secondary" type="button" style={{ marginTop: 8 }} onClick={() => setItems((prev) => [...prev, { ...BLANK_ITEM }])}>
            + {t("creditDebitNotes.addItem")}
          </button>

          <div style={{ marginTop: 12, fontWeight: 700 }}>
            {t("creditDebitNotes.total")}: ₹{total.toFixed(2)}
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
              <th>{t("creditDebitNotes.noteNo")}</th>
              <th>{t("vouchers.date")}</th>
              <th>{t("vouchers.party")}</th>
              <th>{t("vouchers.type")}</th>
              <th>{t("creditDebitNotes.reason")}</th>
              <th>{t("creditDebitNotes.total")}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((n) => (
              <tr key={n.id}>
                <td>
                  <b>{n.note_number}</b>
                </td>
                <td>{n.date}</td>
                <td>{n.party_name}</td>
                <td>
                  <span
                    className="pk-badge"
                    style={
                      n.note_type === "credit"
                        ? { background: "var(--pk-teal-light)", color: "var(--pk-teal-dark)" }
                        : { background: "var(--pk-amber-light)", color: "var(--pk-amber)" }
                    }
                  >
                    {t(n.note_type === "credit" ? "creditDebitNotes.credit" : "creditDebitNotes.debit")}
                  </span>
                </td>
                <td>{n.reason ?? "-"}</td>
                <td>₹{rupees(n.total_paise)}</td>
                <td>
                  <a href="#" onClick={(e) => { e.preventDefault(); window.open(api.printUrl(`/api/credit-debit-notes/${n.id}/print`), "_blank"); }}>
                    {t("common.print")}
                  </a>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={7} style={{ color: "var(--pk-text-muted)" }}>
                  {t("creditDebitNotes.none")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
