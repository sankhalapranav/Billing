import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import type { Product, ProductCategory } from "../api/types";

export default function QuotationSettings() {
  const categories = useQuery({
    queryKey: ["product-categories"],
    queryFn: () => api.get<ProductCategory[]>("/api/products/categories"),
  });
  const [rates, setRates] = useState<Record<number, number>>({});
  const [saved, setSaved] = useState<number | null>(null);

  async function saveRate(product: Product) {
    const rupeesValue = rates[product.id] ?? product.default_rate_paise / 100;
    await api.put(`/api/products/${product.id}?default_rate_paise=${Math.round(rupeesValue * 100)}`);
    setSaved(product.id);
    setTimeout(() => setSaved(null), 1200);
  }

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">Rate card — what the shop charges for each size</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Item</th>
              <th>Size</th>
              <th>Price</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(categories.data || []).flatMap((cat) =>
              cat.products.map((p) => (
                <tr key={p.id}>
                  <td>{cat.name}</td>
                  <td>{p.size_spec}</td>
                  <td>
                    <input
                      type="number"
                      defaultValue={p.default_rate_paise / 100}
                      style={{ width: 100 }}
                      onChange={(e) => setRates({ ...rates, [p.id]: Number(e.target.value) })}
                    />
                  </td>
                  <td>
                    <button className="pk-btn secondary" type="button" onClick={() => saveRate(p)}>
                      {saved === p.id ? "Saved" : "Save"}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
