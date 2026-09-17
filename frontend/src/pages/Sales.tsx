import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

export default function Sales() {
  const data = useQuery({ queryKey: ["annexure-d"], queryFn: () => api.get<any>("/api/sales/annexure-d") });

  return (
    <div className="pk-card">
      <div className="pk-card-title">Annexure D — Micro-irrigation components sold, farmer by farmer</div>
      {(data.data?.months || []).map((m: any) => (
        <div key={m.name} style={{ marginBottom: 10 }}>
          {m.rows.length > 0 && (
            <>
              <div style={{ fontWeight: 600, fontSize: 12.5 }}>{m.name}</div>
              <table className="pk-table">
                <tbody>
                  {m.rows.map((r: any, i: number) => (
                    <tr key={i}>
                      <td>{r.invoice_number}</td>
                      <td>{r.farmer_name}</td>
                      <td>{r.area_ha ?? "-"} ha</td>
                      <td>{r.bill_date}</td>
                      <td>₹{rupees(r.bill_amount_paise)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      ))}
      <div style={{ textAlign: "right", fontWeight: 700 }}>Grand total: ₹{rupees(data.data?.grand_total_paise || 0)}</div>
    </div>
  );
}
