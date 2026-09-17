import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Product, ProductCategory } from "../api/types";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

export default function Purchase() {
  const qc = useQueryClient();
  const suppliers = useQuery({ queryKey: ["suppliers"], queryFn: () => api.get<any[]>("/api/suppliers") });
  const purchases = useQuery({ queryKey: ["purchases"], queryFn: () => api.get<any[]>("/api/purchases") });
  const categories = useQuery({ queryKey: ["product-categories"], queryFn: () => api.get<ProductCategory[]>("/api/products/categories") });

  const [supplierId, setSupplierId] = useState<number | "">("");
  const [billNo, setBillNo] = useState("");
  const [billDate, setBillDate] = useState(new Date().toISOString().slice(0, 10));
  const [productId, setProductId] = useState<number | "">("");
  const [quantity, setQuantity] = useState(0);
  const [rate, setRate] = useState(0);

  async function submit() {
    if (!supplierId || !billNo || !productId) return;
    await api.post("/api/purchases", {
      supplier_id: supplierId,
      bill_no: billNo,
      bill_date: billDate,
      financial_year: "2026-27",
      items: [{ product_id: productId, quantity, rate_paise: Math.round(rate * 100), gst_pct: 12 }],
    });
    setBillNo("");
    setQuantity(0);
    qc.invalidateQueries({ queryKey: ["purchases"] });
    qc.invalidateQueries({ queryKey: ["stock"] });
  }

  const allProducts: Product[] = (categories.data || []).flatMap((c) => c.products);

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">Record a purchase (goods in)</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Supplier</label>
            <select value={supplierId} onChange={(e) => setSupplierId(Number(e.target.value))}>
              <option value="">--</option>
              {(suppliers.data || []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>Bill No.</label>
            <input value={billNo} onChange={(e) => setBillNo(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>Bill Date</label>
            <input type="date" value={billDate} onChange={(e) => setBillDate(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>Product</label>
            <select value={productId} onChange={(e) => setProductId(Number(e.target.value))}>
              <option value="">--</option>
              {allProducts.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.size_spec}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>Quantity</label>
            <input type="number" value={quantity} onChange={(e) => setQuantity(Number(e.target.value))} />
          </div>
          <div className="pk-field">
            <label>Rate</label>
            <input type="number" value={rate} onChange={(e) => setRate(Number(e.target.value))} />
          </div>
        </div>
        <button className="pk-btn" style={{ marginTop: 10 }} onClick={submit}>
          + Add a bill
        </button>
      </div>

      <div className="pk-card">
        <div className="pk-card-title">Purchase history</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Bill No.</th>
              <th>Date</th>
              <th>Total</th>
            </tr>
          </thead>
          <tbody>
            {(purchases.data || []).map((p) => (
              <tr key={p.id}>
                <td>{p.bill_no}</td>
                <td>{p.bill_date}</td>
                <td>₹{rupees(p.total_paise)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
