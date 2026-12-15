import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { ProductCategory } from "../api/types";

export default function Products() {
  const { t } = useTranslation();
  const categories = useQuery({ queryKey: ["product-categories"], queryFn: () => api.get<ProductCategory[]>("/api/products/categories") });

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.products")}</h1>
      </div>

      <div className="pk-card">
      <table className="pk-table">
        <thead>
          <tr>
            <th>Category</th>
            <th>Size</th>
            <th>Unit</th>
            <th>Default Rate</th>
          </tr>
        </thead>
        <tbody>
          {(categories.data || []).flatMap((cat) =>
            cat.products.map((p) => (
              <tr key={p.id}>
                <td>{cat.name}</td>
                <td>{p.size_spec}</td>
                <td>{p.unit}</td>
                <td>₹{(p.default_rate_paise / 100).toFixed(2)}</td>
              </tr>
            ))
          )}
        </tbody>
      </table>
      </div>
    </div>
  );
}
