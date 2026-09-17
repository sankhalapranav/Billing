import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api/client";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

export default function InvoiceDetail() {
  const params = useParams();
  const [invoice, setInvoice] = useState<any>(null);

  useEffect(() => {
    if (params.id) api.get(`/api/invoices/${params.id}`).then(setInvoice);
  }, [params.id]);

  if (!invoice) return <div>Loading...</div>;

  return (
    <div className="pk-card">
      <div className="pk-card-title">{invoice.invoice_number}</div>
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
  );
}
