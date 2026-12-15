import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

interface GstSide {
  taxable_value_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  total_gst_paise: number;
  invoice_count?: number;
  purchase_count?: number;
}

interface GstSummaryResponse {
  output: GstSide;
  input: GstSide;
  net_payable_paise: number;
}

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

function monthRange(monthStr: string): [string, string] {
  const [y, m] = monthStr.split("-").map(Number);
  const from = `${monthStr}-01`;
  const lastDay = new Date(y, m, 0).getDate();
  const to = `${monthStr}-${String(lastDay).padStart(2, "0")}`;
  return [from, to];
}

// GST Summary -- output GST (from Invoices) against input GST / ITC
// (from Purchases), computed live for the selected month, never cached
// or stored. The reference app's own screen; reuses the same Invoice/
// PurchaseItem rows the Sales and Purchase registers already read.
export default function GstSummary() {
  const { t } = useTranslation();
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const [dateFrom, dateTo] = monthRange(month);

  const summary = useQuery({
    queryKey: ["gst-summary", dateFrom, dateTo],
    queryFn: () => api.get<GstSummaryResponse>(`/api/reports/gst-summary?date_from=${dateFrom}&date_to=${dateTo}`),
  });

  const data = summary.data;

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.gstSummary")}</h1>
      </div>

      <div className="pk-card">
        <div className="pk-field" style={{ maxWidth: 220 }}>
          <label>{t("gstSummary.month")}</label>
          <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
        </div>
      </div>

      {data && (
        <>
          <div className="pk-stat-grid">
            <div className="pk-stat-card pk-stat-card--teal">
              <div className="pk-stat-label">{t("gstSummary.outputGst")}</div>
              <div className="pk-stat-value">₹{rupees(data.output.total_gst_paise)}</div>
              <div className="pk-stat-hint">{t("gstSummary.invoiceCount", { count: data.output.invoice_count || 0 })}</div>
            </div>
            <div className="pk-stat-card pk-stat-card--amber">
              <div className="pk-stat-label">{t("gstSummary.inputGst")}</div>
              <div className="pk-stat-value">₹{rupees(data.input.total_gst_paise)}</div>
              <div className="pk-stat-hint">{t("gstSummary.purchaseCount", { count: data.input.purchase_count || 0 })}</div>
            </div>
            <div className={"pk-stat-card " + (data.net_payable_paise >= 0 ? "pk-stat-card--rose" : "pk-stat-card--blue")}>
              <div className="pk-stat-label">{data.net_payable_paise >= 0 ? t("gstSummary.netPayable") : t("gstSummary.itcCarryForward")}</div>
              <div className="pk-stat-value">₹{rupees(Math.abs(data.net_payable_paise))}</div>
            </div>
          </div>

          <div className="pk-card">
            <div className="pk-card-title">{t("gstSummary.outputGst")} — {t("gstSummary.sales")}</div>
            <table className="pk-table" style={{ maxWidth: 480 }}>
              <tbody>
                <tr>
                  <td>{t("gstSummary.taxableValue")}</td>
                  <td>₹{rupees(data.output.taxable_value_paise)}</td>
                </tr>
                <tr>
                  <td>CGST</td>
                  <td>₹{rupees(data.output.cgst_paise)}</td>
                </tr>
                <tr>
                  <td>SGST</td>
                  <td>₹{rupees(data.output.sgst_paise)}</td>
                </tr>
                <tr>
                  <td>
                    <b>{t("gstSummary.totalGst")}</b>
                  </td>
                  <td>
                    <b>₹{rupees(data.output.total_gst_paise)}</b>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div className="pk-card">
            <div className="pk-card-title">{t("gstSummary.inputGst")} — {t("gstSummary.purchases")}</div>
            <table className="pk-table" style={{ maxWidth: 480 }}>
              <tbody>
                <tr>
                  <td>{t("gstSummary.taxableValue")}</td>
                  <td>₹{rupees(data.input.taxable_value_paise)}</td>
                </tr>
                <tr>
                  <td>CGST</td>
                  <td>₹{rupees(data.input.cgst_paise)}</td>
                </tr>
                <tr>
                  <td>SGST</td>
                  <td>₹{rupees(data.input.sgst_paise)}</td>
                </tr>
                <tr>
                  <td>
                    <b>{t("gstSummary.totalGst")}</b>
                  </td>
                  <td>
                    <b>₹{rupees(data.input.total_gst_paise)}</b>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
