import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";

function monthRange(monthStr: string): [string, string] {
  const [y, m] = monthStr.split("-").map(Number);
  const from = `${monthStr}-01`;
  const lastDay = new Date(y, m, 0).getDate();
  const to = `${monthStr}-${String(lastDay).padStart(2, "0")}`;
  return [from, to];
}

// Tally Export -- downloads a Tally-importable XML (Sales vouchers from
// Invoices, Purchase vouchers from Purchases, Receipt/Payment vouchers
// from the Voucher table) for the selected month, built fresh from the
// same rows GST Summary and the Sales/Purchase registers already read.
export default function TallyExport() {
  const { t } = useTranslation();
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7));

  function download() {
    const [dateFrom, dateTo] = monthRange(month);
    window.open(api.printUrl(`/api/reports/tally-export?date_from=${dateFrom}&date_to=${dateTo}`), "_blank");
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("tallyExport.title")}</h1>
      </div>
      <div className="pk-page-summary">{t("tallyExport.description")}</div>

      <div className="pk-card">
        <div className="pk-field" style={{ maxWidth: 220 }}>
        <label>{t("gstSummary.month")}</label>
        <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
      </div>
      <div style={{ marginTop: 10 }}>
        <button className="pk-btn" type="button" onClick={download}>
          {t("tallyExport.download")}
        </button>
      </div>
      </div>
    </div>
  );
}
