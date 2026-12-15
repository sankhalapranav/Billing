import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { SchemeFile } from "../api/types";

export default function DripLayout() {
  const files = useQuery({ queryKey: ["scheme-files"], queryFn: () => api.get<SchemeFile[]>("/api/scheme-files") });

  return (
    <div>
      <div className="pk-page-header">
        <h1>Drip Design</h1>
      </div>
      <div className="pk-page-summary">{files.data?.length || 0} scheme file(s)</div>

      <div className="pk-card">
        <div className="pk-card-title">Open a file to design its layout</div>
      <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
        The map, water source, and lateral/submain layout live inside each farmer file's "Material &amp; Layout"
        step, alongside its material list — open a file to design its layout.
      </div>
      <table className="pk-table">
        <tbody>
          {(files.data || []).map((f) => (
            <tr key={f.id}>
              <td>{f.file_number}</td>
              <td>{f.irrigation_area_ha ?? "-"} ha</td>
              <td>
                <Link to={`/farmer-filing/${f.id}`}>Open layout</Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}
