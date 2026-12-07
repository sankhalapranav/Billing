import { useEffect, useState } from "react";
import { api } from "../../api/client";

const DOC_TYPES = [
  "application_receipt",
  "aadhaar",
  "7_12",
  "8a",
  "bank_passbook",
  "farmer_id",
  "caste_certificate",
  "other",
];

export function DocumentsPanel({ farmerId }: { farmerId: number }) {
  const [docs, setDocs] = useState<any[]>([]);
  const [docType, setDocType] = useState(DOC_TYPES[0]);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const list = await api.get<any[]>(`/api/farmers/${farmerId}/documents`);
    setDocs(list);
  }

  useEffect(() => {
    refresh();
  }, [farmerId]);

  async function upload() {
    if (!file) return;
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      await fetch(`/api/farmers/${farmerId}/documents?doc_type=${docType}`, {
        method: "POST",
        body: form,
        credentials: "include",
      });
      setFile(null);
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="pk-card-title">Documents</div>
      <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 10 }}>
        <select value={docType} onChange={(e) => setDocType(e.target.value)}>
          {DOC_TYPES.map((t) => (
            <option key={t} value={t}>
              {t.replace(/_/g, " ")}
            </option>
          ))}
        </select>
        <input type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        <button className="pk-btn secondary" type="button" onClick={upload} disabled={!file || busy}>
          Upload
        </button>
      </div>
      <table className="pk-table">
        <tbody>
          {docs.map((d) => (
            <tr key={d.id}>
              <td>{d.doc_type.replace(/_/g, " ")}</td>
              <td>{d.status}</td>
            </tr>
          ))}
          {docs.length === 0 && (
            <tr>
              <td style={{ color: "var(--pk-text-muted)" }}>No documents uploaded yet.</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
