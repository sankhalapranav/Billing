import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export default function StockRegister() {
  const stock = useQuery({ queryKey: ["stock"], queryFn: () => api.get<any[]>("/api/stock") });
  const low = useQuery({ queryKey: ["stock-low"], queryFn: () => api.get<any[]>("/api/stock/low") });

  return (
    <div>
      {low.data && low.data.length > 0 && (
        <div className="pk-card" style={{ borderColor: "#f3caca" }}>
          <div className="pk-card-title" style={{ color: "var(--pk-danger)" }}>
            Low stock
          </div>
          {low.data.map((r) => (
            <div key={r.product_id} className="pk-checklist-item" style={{ background: "#fdeaea", color: "#a83a3a" }}>
              {r.category} — {r.size_spec}: {r.balance} {r.unit}
            </div>
          ))}
        </div>
      )}
      <div className="pk-card">
        <div className="pk-card-title">Current stock</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Category</th>
              <th>Size</th>
              <th>Balance</th>
              <th>Unit</th>
            </tr>
          </thead>
          <tbody>
            {(stock.data || []).map((r) => (
              <tr key={r.product_id}>
                <td>{r.category}</td>
                <td>{r.size_spec}</td>
                <td>{r.balance}</td>
                <td>{r.unit}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
