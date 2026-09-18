import { useSearchParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export default function SearchResults() {
  const [params] = useSearchParams();
  const q = params.get("q") || "";

  const farmers = useQuery({ queryKey: ["search-farmers", q], queryFn: () => api.get<any[]>(`/api/farmers?search=${encodeURIComponent(q)}`), enabled: !!q });
  const files = useQuery({ queryKey: ["search-files", q], queryFn: () => api.get<any[]>(`/api/scheme-files?search=${encodeURIComponent(q)}`), enabled: !!q });
  const quotations = useQuery({ queryKey: ["search-quotations", q], queryFn: () => api.get<any[]>(`/api/quotations?search=${encodeURIComponent(q)}`), enabled: !!q });

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">Farmers</div>
        {(farmers.data || []).map((f) => (
          <div key={f.id}>{f.name} — {f.mobile}</div>
        ))}
      </div>
      <div className="pk-card">
        <div className="pk-card-title">Scheme Files</div>
        {(files.data || []).map((f) => (
          <div key={f.id}>
            <Link to={`/farmer-filing/${f.id}`}>{f.file_number}</Link>
          </div>
        ))}
      </div>
      <div className="pk-card">
        <div className="pk-card-title">Quotations</div>
        {(quotations.data || []).map((q) => (
          <div key={q.id}>
            <Link to={`/quotations/${q.id}`}>{q.quotation_number}</Link>
          </div>
        ))}
      </div>
    </div>
  );
}
