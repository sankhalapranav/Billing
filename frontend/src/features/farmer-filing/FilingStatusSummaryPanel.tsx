import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { FilingStatusSummary } from "../../api/types";

function rupees(paise: number | null) {
  if (paise == null) return "—";
  return "₹" + (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

const DIMENSION_LABELS: Record<string, Record<string, string>> = {
  quotation_status: {
    not_quoted: "Not Quoted",
    open: "Quoted",
    billed: "Billed",
  },
  documents_status: {
    not_started: "Not Started",
    pending: "Pending Verification",
    rejected: "Action Needed",
    verified: "Verified",
  },
  delivery_status: {
    not_applicable: "—",
    not_started: "Not Started",
    partial: "Partially Delivered",
    complete: "Fully Delivered",
  },
  invoice_status: {
    not_invoiced: "Not Invoiced",
    invoiced: "Invoiced",
  },
  payment_status: {
    not_applicable: "—",
    unpaid: "Unpaid",
    partial: "Partially Paid",
    paid: "Paid",
  },
  subsidy_status: {
    not_claimed: "Not Claimed",
    claimed: "Claimed",
    received: "Received",
  },
};

const DIMENSION_COLOR: Record<string, string> = {
  not_quoted: "var(--pk-text-muted)",
  not_started: "var(--pk-text-muted)",
  not_applicable: "var(--pk-text-muted)",
  not_invoiced: "var(--pk-text-muted)",
  not_claimed: "var(--pk-text-muted)",
  open: "var(--pk-amber)",
  pending: "var(--pk-amber)",
  partial: "var(--pk-amber)",
  unpaid: "var(--pk-rose)",
  rejected: "var(--pk-danger)",
  billed: "var(--pk-teal-dark)",
  verified: "var(--pk-teal-dark)",
  complete: "var(--pk-teal-dark)",
  invoiced: "var(--pk-teal-dark)",
  paid: "var(--pk-teal-dark)",
  claimed: "var(--pk-amber)",
  received: "var(--pk-teal-dark)",
};

function Dimension({
  title,
  dimensionKey,
  value,
  labelOverride,
}: {
  title: string;
  dimensionKey: string;
  value: string;
  labelOverride?: string;
}) {
  const label = labelOverride || DIMENSION_LABELS[dimensionKey]?.[value] || value;
  return (
    <div style={{ minWidth: 120 }}>
      <div style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>{title}</div>
      <div style={{ fontSize: 13, fontWeight: 600, color: DIMENSION_COLOR[value] || "inherit" }}>{label}</div>
    </div>
  );
}

// 7 independent status dimensions (Quotation/Filing/Documents/Delivery/
// Invoice/Payment/Subsidy) plus the financial summary, all computed
// server-side (app/services/filing_summary.py) from data that already
// exists elsewhere -- this panel never writes anything, it's purely a
// consolidated read of a filing's real-world progress, since in
// practice these six don't move in lockstep with the filing's own
// government-pipeline stage.
export function FilingStatusSummaryPanel({ schemeFileId }: { schemeFileId: number }) {
  const summary = useQuery({
    queryKey: ["filing-status-summary", schemeFileId],
    queryFn: () => api.get<FilingStatusSummary>(`/api/scheme-files/${schemeFileId}/status-summary`),
  });

  const s = summary.data;
  if (!s) return null;

  return (
    <div className="pk-card">
      <div className="pk-card-title">Filing Status at a Glance</div>
      <div style={{ display: "flex", gap: 18, flexWrap: "wrap", marginBottom: 16 }}>
        <Dimension title="Quotation" dimensionKey="quotation_status" value={s.quotation_status} />
        <Dimension title="Filing" dimensionKey="filing_status" value={s.filing_status} labelOverride={s.filing_status_label} />
        <Dimension title="Documents" dimensionKey="documents_status" value={s.documents_status} />
        <Dimension title="Delivery" dimensionKey="delivery_status" value={s.delivery_status} />
        <Dimension title="Invoice" dimensionKey="invoice_status" value={s.invoice_status} />
        <Dimension title="Payment" dimensionKey="payment_status" value={s.payment_status} />
        <Dimension title="Subsidy" dimensionKey="subsidy_status" value={s.subsidy_status} />
      </div>

      <table className="pk-table" style={{ maxWidth: 420 }}>
        <tbody>
          <tr>
            <td>Quotation Amount</td>
            <td>{rupees(s.quotation_amount_paise)}</td>
          </tr>
          <tr>
            <td>Tax Invoice Amount</td>
            <td>{rupees(s.tax_invoice_amount_paise)}</td>
          </tr>
          <tr>
            <td>Farmer Payment Received</td>
            <td>{rupees(s.farmer_payment_received_paise)}</td>
          </tr>
          <tr>
            <td>Farmer Balance</td>
            <td style={{ color: s.farmer_balance_paise ? "var(--pk-rose)" : "inherit" }}>
              {rupees(s.farmer_balance_paise)}
            </td>
          </tr>
          <tr>
            <td>Expected Subsidy</td>
            <td>{rupees(s.expected_subsidy_paise)}</td>
          </tr>
          <tr>
            <td>Subsidy Claimed</td>
            <td>{rupees(s.subsidy_claimed_paise)}</td>
          </tr>
          <tr>
            <td>Subsidy Received</td>
            <td>{rupees(s.subsidy_received_paise)}</td>
          </tr>
          <tr>
            <td>
              <b>Subsidy Pending</b>
            </td>
            <td>
              <b>{rupees(s.subsidy_pending_paise)}</b>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}
