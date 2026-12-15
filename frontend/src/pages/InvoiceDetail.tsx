import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api/client";
import { BatchNoSelect } from "../components/BatchNoSelect";

interface Payment {
  id: number;
  date: string;
  amount_paise: number;
  method: string;
  note: string | null;
}

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

export default function InvoiceDetail() {
  const params = useParams();
  const [invoice, setInvoice] = useState<any>(null);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("Cash");
  const [error, setError] = useState("");
  const [savingBatchId, setSavingBatchId] = useState<number | null>(null);

  const refresh = () => {
    if (!params.id) return;
    api.get(`/api/invoices/${params.id}`).then(setInvoice);
    api.get<Payment[]>(`/api/invoices/${params.id}/payments`).then(setPayments);
  };

  useEffect(refresh, [params.id]);

  const setItemBatch = async (itemId: number, batchNo: string | null, cmlNo: string | null) => {
    setSavingBatchId(itemId);
    try {
      await api.put(`/api/invoices/${params.id}/items/${itemId}/batch`, { batch_no: batchNo, cml_no: cmlNo });
      refresh();
    } finally {
      setSavingBatchId(null);
    }
  };

  const submitPayment = async () => {
    setError("");
    const amountPaise = Math.round(parseFloat(amount) * 100);
    if (!amountPaise || amountPaise <= 0) return;
    try {
      await api.post(
        `/api/invoices/${params.id}/payments`,
        {
          amount_paise: amountPaise,
          date: new Date().toISOString().slice(0, 10),
          method,
        },
        { queueOffline: true, label: `Payment received: invoice ${params.id}` }
      );
      setAmount("");
      refresh();
    } catch (e: any) {
      setError(e?.message || "Payment could not be recorded");
    }
  };

  if (!invoice) return <div>Loading...</div>;

  // Label -> batch number(s), derived straight from each item's own real
  // batch_no (one per "fixed_cost"-section description, never for a
  // fitting/accessory -- Quotation has no batch numbers at all). More
  // than one distinct batch_no under the same description (two
  // deliveries from different purchase batches) joins with "/" -- this
  // is "more than one batch number" actually showing, not one silently
  // picked over the other.
  const batchSummary: Record<string, string[]> = {};
  for (const it of invoice.items || []) {
    if ((it.section ?? "fixed_cost") !== "fixed_cost") continue;
    const label = (it.description || "").trim();
    if (!label) continue;
    const bucket = batchSummary[label] || (batchSummary[label] = []);
    const batch = (it.batch_no || "").trim();
    if (batch && !bucket.includes(batch)) bucket.push(batch);
  }

  return (
    <div>
    <div className="pk-card">
      <div className="pk-card-title">{invoice.invoice_number}</div>
      <table className="pk-table" style={{ marginBottom: 14 }}>
        <thead>
          <tr>
            <th>Item</th>
            <th>Batch No.</th>
            <th>CML No.</th>
            <th>Qty</th>
            <th>Unit</th>
            <th>Rate</th>
            <th>Amount</th>
          </tr>
        </thead>
        <tbody>
          {(invoice.items || []).map((it: any) => (
            <tr key={it.id}>
              <td>{it.description}</td>
              <td>
                <BatchNoSelect
                  productId={it.product_id}
                  value={it.batch_no}
                  onChange={(v) => setItemBatch(it.id, v, it.cml_no)}
                />
                {savingBatchId === it.id && <span style={{ fontSize: 11, color: "var(--pk-text-muted)" }}> saving...</span>}
              </td>
              <td>
                <input
                  defaultValue={it.cml_no || ""}
                  style={{ width: 100 }}
                  onBlur={(e) => setItemBatch(it.id, it.batch_no, e.target.value)}
                />
              </td>
              <td>{it.quantity}</td>
              <td>{it.unit}</td>
              <td>₹{rupees(it.rate_paise)}</td>
              <td>₹{rupees(it.amount_paise)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {Object.keys(batchSummary).length > 0 && (
        <table className="pk-table" style={{ maxWidth: 420, marginBottom: 14 }}>
          <tbody>
            {Object.entries(batchSummary).map(([label, batches]) => (
              <tr key={label}>
                <td>Batch No. {label}</td>
                <td>{batches.join("/") || <span style={{ color: "var(--pk-text-muted)" }}>-</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <table className="pk-table" style={{ maxWidth: 360 }}>
        <tbody>
          <tr>
            <td>Subtotal</td>
            <td>₹{rupees(invoice.subtotal_paise)}</td>
          </tr>
          <tr>
            <td>CGST</td>
            <td>₹{rupees(invoice.cgst_paise)}</td>
          </tr>
          <tr>
            <td>SGST</td>
            <td>₹{rupees(invoice.sgst_paise)}</td>
          </tr>
          <tr>
            <td>
              <b>Total</b>
            </td>
            <td>
              <b>₹{rupees(invoice.total_paise)}</b>
            </td>
          </tr>
          <tr>
            <td>Balance</td>
            <td>₹{rupees(invoice.balance_paise)}</td>
          </tr>
        </tbody>
      </table>
      <button className="pk-btn secondary" onClick={() => window.open(api.printUrl(`/api/invoices/${invoice.id}/print`), "_blank")}>
        Preview / Print
      </button>
      {invoice.scheme_file_id && (
        <button
          className="pk-btn"
          style={{ marginLeft: 8 }}
          onClick={() => window.open(api.printUrl(`/api/scheme-files/${invoice.scheme_file_id}/papers/all`), "_blank")}
        >
          Print all scheme papers (Annexure 5, 6, 7 + Tax Invoice)
        </button>
      )}
    </div>

    <div className="pk-card">
      <div className="pk-card-title">Payments</div>
      <table className="pk-table" style={{ maxWidth: 480 }}>
        <thead>
          <tr>
            <th>Date</th>
            <th>Amount</th>
            <th>Method</th>
          </tr>
        </thead>
        <tbody>
          {payments.map((p) => (
            <tr key={p.id}>
              <td>{p.date}</td>
              <td>₹{rupees(p.amount_paise)}</td>
              <td>{p.method}</td>
            </tr>
          ))}
          {payments.length === 0 && (
            <tr>
              <td colSpan={3} style={{ color: "var(--pk-text-muted)" }}>
                No payments recorded yet.
              </td>
            </tr>
          )}
        </tbody>
      </table>

      {invoice.balance_paise > 0 && (
        <div style={{ display: "flex", gap: 8, alignItems: "center", marginTop: 12 }}>
          <input
            className="pk-search"
            style={{ margin: 0, maxWidth: 160 }}
            type="number"
            placeholder="Amount (₹)"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
          <select className="pk-search" style={{ margin: 0, maxWidth: 140 }} value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="Cash">Cash</option>
            <option value="UPI">UPI</option>
            <option value="Bank Transfer">Bank Transfer</option>
            <option value="Cheque">Cheque</option>
          </select>
          <button className="pk-btn" onClick={submitPayment}>
            Record Payment
          </button>
        </div>
      )}
      {error && <div style={{ color: "var(--pk-rose)", marginTop: 8 }}>{error}</div>}
    </div>
    </div>
  );
}
