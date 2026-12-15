import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { BatchNoSelect } from "../../components/BatchNoSelect";
import type { DeliveryChallan, DeliveryReconciliationLine } from "../../api/types";

type DraftItem = {
  quotation_item_id: number;
  product_id: number | null;
  description: string;
  quantity: number;
  unit: string;
  balance: number;
  batch_no: string | null;
  cml_no: string | null;
};

// Items/qty only -- no rate, no amount, anywhere on this panel or the
// document it creates. Costing stays on the Quotation/Invoice; this is
// proof of what actually left the shop for the farmer. Drafted from the
// ordered-vs-delivered reconciliation, never from the BOQ directly, so a
// challan can never deliver more than what's actually still owed on the
// quotation -- the backend enforces the same limit independently.
export function DeliveryChallanPanel({ schemeFileId }: { schemeFileId: number }) {
  const queryClient = useQueryClient();
  const [drafting, setDrafting] = useState(false);
  const [draftItems, setDraftItems] = useState<DraftItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reconciliation = useQuery({
    queryKey: ["delivery-reconciliation", schemeFileId],
    queryFn: () => api.get<DeliveryReconciliationLine[]>(`/api/delivery-challans/reconciliation?scheme_file_id=${schemeFileId}`),
  });

  const challans = useQuery({
    queryKey: ["delivery-challans", schemeFileId],
    queryFn: () => api.get<DeliveryChallan[]>(`/api/delivery-challans?scheme_file_id=${schemeFileId}`),
  });

  const pendingLines = (reconciliation.data || []).filter((l) => l.balance > 0);

  function startDraft() {
    setDraftItems(
      pendingLines.map((l) => ({
        quotation_item_id: l.quotation_item_id,
        product_id: l.product_id,
        description: l.description,
        quantity: l.balance,
        unit: l.unit,
        balance: l.balance,
        batch_no: null,
        cml_no: null,
      }))
    );
    setDrafting(true);
    setError(null);
  }

  function updateDraft(index: number, patch: Partial<DraftItem>) {
    setDraftItems(draftItems.map((it, i) => (i === index ? { ...it, ...patch } : it)));
  }

  function removeDraft(index: number) {
    setDraftItems(draftItems.filter((_, i) => i !== index));
  }

  async function saveDraft() {
    const items = draftItems.filter((i) => i.quantity > 0);
    if (items.length === 0) return;
    setSaving(true);
    setError(null);
    try {
      await api.post(
        "/api/delivery-challans",
        {
          scheme_file_id: schemeFileId,
          date: new Date().toISOString().slice(0, 10),
          items: items.map((it, idx) => ({
            quotation_item_id: it.quotation_item_id,
            product_id: it.product_id,
            description: it.description,
            quantity: it.quantity,
            unit: it.unit,
            sort_order: idx,
            batch_no: it.batch_no,
            cml_no: it.cml_no,
          })),
        },
        {
          queueOffline: true,
          isCreate: true,
          label: `Delivery challan: ${items.length} item${items.length === 1 ? "" : "s"}`,
        }
      );
      setDrafting(false);
      setDraftItems([]);
      queryClient.invalidateQueries({ queryKey: ["delivery-challans", schemeFileId] });
      queryClient.invalidateQueries({ queryKey: ["delivery-reconciliation", schemeFileId] });
    } catch (e: any) {
      setError(e.message || "Could not save the delivery challan.");
    } finally {
      setSaving(false);
    }
  }

  function openPrint(id: number) {
    window.open(api.printUrl(`/api/delivery-challans/${id}/print`), "_blank");
  }

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div className="pk-card-title" style={{ margin: 0 }}>
          Delivery Challan
        </div>
        {!drafting && (
          <button className="pk-btn secondary" type="button" onClick={startDraft} disabled={pendingLines.length === 0}>
            + New Delivery Challan
          </button>
        )}
      </div>
      <p style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: 2 }}>
        Items actually handed to the farmer on this visit -- no rate or amount, that stays on the Quotation/Invoice.
        Material delivered over more than one visit just means more than one challan below.
      </p>

      {!drafting && reconciliation.data && reconciliation.data.length > 0 && (
        <table className="pk-table" style={{ marginTop: 10 }}>
          <thead>
            <tr>
              <th>Item</th>
              <th>Ordered</th>
              <th>Delivered</th>
              <th>Pending</th>
            </tr>
          </thead>
          <tbody>
            {reconciliation.data.map((l) => (
              <tr key={l.quotation_item_id}>
                <td>{l.description}</td>
                <td>
                  {l.ordered} {l.unit}
                </td>
                <td>
                  {l.delivered} {l.unit}
                </td>
                <td style={{ color: l.balance > 0 ? "var(--pk-amber)" : "var(--pk-teal-dark)" }}>
                  {l.balance} {l.unit}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {drafting && (
        <div style={{ marginTop: 10 }}>
          <table className="pk-table">
            <thead>
              <tr>
                <th>Item</th>
                <th>Pending</th>
                <th>Deliver now</th>
                <th>Unit</th>
                <th>Batch No.</th>
                <th>CML No.</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {draftItems.map((item, index) => (
                <tr key={index}>
                  <td>{item.description}</td>
                  <td>
                    {item.balance} {item.unit}
                  </td>
                  <td>
                    <input
                      type="number"
                      value={item.quantity}
                      max={item.balance}
                      min={0}
                      onChange={(e) => updateDraft(index, { quantity: Math.min(Number(e.target.value), item.balance) })}
                      style={{ width: 80 }}
                    />
                  </td>
                  <td>{item.unit}</td>
                  <td>
                    <BatchNoSelect
                      productId={item.product_id}
                      value={item.batch_no}
                      onChange={(v) => updateDraft(index, { batch_no: v })}
                    />
                  </td>
                  <td>
                    <input
                      value={item.cml_no || ""}
                      onChange={(e) => updateDraft(index, { cml_no: e.target.value || null })}
                      style={{ width: 90 }}
                    />
                  </td>
                  <td>
                    <button className="pk-btn danger" type="button" onClick={() => removeDraft(index)}>
                      ×
                    </button>
                  </td>
                </tr>
              ))}
              {draftItems.length === 0 && (
                <tr>
                  <td colSpan={7} style={{ color: "var(--pk-text-muted)" }}>
                    Nothing left to deliver on this quotation.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
          {error && (
            <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginTop: 8 }}>
              {error}
            </div>
          )}
          <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
            <button className="pk-btn" type="button" onClick={saveDraft} disabled={saving}>
              {saving ? "Saving..." : "Save Delivery Challan"}
            </button>
            <button className="pk-btn secondary" type="button" onClick={() => setDrafting(false)}>
              Cancel
            </button>
          </div>
        </div>
      )}

      {(challans.data || []).length > 0 && (
        <table className="pk-table" style={{ marginTop: 14 }}>
          <thead>
            <tr>
              <th>Challan No.</th>
              <th>Date</th>
              <th>Items</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(challans.data || []).map((dc) => (
              <tr key={dc.id}>
                <td>{dc.challan_number}</td>
                <td>{dc.date}</td>
                <td>{dc.items.length}</td>
                <td>
                  <button className="pk-btn secondary" type="button" onClick={() => openPrint(dc.id)}>
                    Preview / Print
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
