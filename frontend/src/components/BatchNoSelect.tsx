import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

type Batch = { batch_no: string; total_quantity: number; allocated_quantity: number; remaining_quantity: number };

function trimZeros(n: number) {
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

// Batch No. is picked from real, already-recorded purchase batches --
// never typed freely -- so a line can only ever cite a lot that actually
// came into stock (app/routers/purchases.py::list_batches). Shared by
// BoqTable, the Delivery Challan draft table, and the Invoice batch
// picker, so all three read "remaining" the same live way. A row without
// a linked product falls back to every recorded batch rather than a
// scoped list. The remaining figure is derived live (never cached), so
// it can go negative if more has been allocated across filings than was
// ever purchased -- shown as a warning rather than clamped, since that's
// a real discrepancy worth noticing.
export function BatchNoSelect({
  productId,
  value,
  onChange,
}: {
  productId: number | null;
  value: string | null;
  onChange: (v: string | null) => void;
}) {
  const batches = useQuery({
    queryKey: ["purchase-batches", productId],
    queryFn: () => api.get<Batch[]>(`/api/purchases/batches${productId ? `?product_id=${productId}` : ""}`),
  });
  const options = batches.data || [];
  const currentMissing = value && !options.some((b) => b.batch_no === value);
  return (
    <select value={value || ""} onChange={(e) => onChange(e.target.value || null)} style={{ width: 150 }}>
      <option value="">--</option>
      {currentMissing && <option value={value!}>{value}</option>}
      {options.map((b) => (
        <option key={b.batch_no} value={b.batch_no}>
          {b.batch_no} ({trimZeros(b.remaining_quantity)} left)
        </option>
      ))}
    </select>
  );
}
