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

export function DocumentsPanel({ farmerId, schemeFileId }: { farmerId: number; schemeFileId?: number }) {
  const [docs, setDocs] = useState<any[]>([]);
  const [docType, setDocType] = useState(DOC_TYPES[0]);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [extractedMessage, setExtractedMessage] = useState<string | null>(null);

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
    setExtractedMessage(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const schemeFileParam = schemeFileId ? `&scheme_file_id=${schemeFileId}` : "";
      // api.printUrl adds the X-Business-Id header's query-param fallback
      // (and the native-app auth token) -- needed here since a plain
      // fetch() with a FormData body can't carry the custom header
      // client.ts's own api.post() would otherwise attach.
      const resp = await fetch(api.printUrl(`/api/farmers/${farmerId}/documents?doc_type=${docType}${schemeFileParam}`), {
        method: "POST",
        body: form,
        credentials: "include",
      });
      const body = await resp.json().catch(() => null);
      if (body?.extracted) {
        const bits = [
          body.extracted.application_number ? `Application No. ${body.extracted.application_number}` : null,
          body.extracted.application_date ? `dated ${body.extracted.application_date}` : null,
        ].filter(Boolean);
        if (bits.length) setExtractedMessage(`Read from the receipt and saved: ${bits.join(", ")}.`);
      }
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
      {docType === "application_receipt" && (
        <p style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: -4, marginBottom: 10 }}>
          For a MahaDBT/PMKSY filing, uploading the Application Receipt PDF here fills in the Application Number and
          Date automatically (Review step) instead of retyping them. POCRA's own receipt isn't read this way.
        </p>
      )}
      {extractedMessage && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-teal-light)", color: "var(--pk-teal-dark)", marginBottom: 10 }}>
          {extractedMessage}
        </div>
      )}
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
