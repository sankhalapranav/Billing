import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Capacitor } from "@capacitor/core";
import { Camera, CameraResultType, CameraSource } from "@capacitor/camera";
import { api } from "../api/client";
import { scanBillFile } from "../lib/billOcr";
import { parseBillOcr, type ParsedBill, type ProductChoice, type ScanTemplate } from "../lib/billParser";

// A 1% (or 50 paise, whichever is larger) gap between what the parsed
// items add up to and the bill's own printed subtotal is treated as
// "close enough" -- OCR/line-matching noise, rounding on the bill itself,
// and a stray unmatched row can all cause a few-paise difference even on
// a bill parsed correctly. Anything wider than that is worth flagging so
// the operator checks before saving, per the shop's own "never silently
// post an incorrect purchase" requirement -- this never blocks saving,
// it only warns.
function totalsMismatch(computedPaise: number, extractedPaise: number | null): boolean {
  if (extractedPaise == null || extractedPaise === 0) return false;
  const diff = Math.abs(computedPaise - extractedPaise);
  return diff > Math.max(50, extractedPaise * 0.01);
}

function isNativeAndroid(): boolean {
  return Capacitor.isNativePlatform() && Capacitor.getPlatform() === "android";
}

function dataUrlToFile(dataUrl: string, filename: string): File {
  const [header, base64] = dataUrl.split(",");
  const mime = header.match(/data:(.*);base64/)?.[1] || "image/jpeg";
  const bytes = atob(base64);
  const arr = new Uint8Array(bytes.length);
  for (let i = 0; i < bytes.length; i++) arr[i] = bytes.charCodeAt(i);
  return new File([arr], filename, { type: mime });
}

// Scans a photographed or uploaded purchase bill and hands the parsed
// result up to the Add Bill form, which pre-fills from it -- this panel
// never saves anything itself. OCR runs entirely on-device (Tesseract.js,
// free, no API key); accuracy on a real paper bill is good but not
// perfect, which is exactly why this only ever *pre-fills* a form the
// operator still reviews and confirms, the same as every other row in
// that form.
export function ScanBillPanel({
  products,
  suppliers,
  shopGstin,
  supplierId,
  onParsed,
  onSupplierDetected,
}: {
  products: ProductChoice[];
  // Only the fields needed to match a bill's printed GSTIN back to an
  // existing supplier record -- optional, since a shop with no suppliers
  // on file yet (or none with a GSTIN saved) just skips the detection.
  suppliers?: { id: number; gstin: string | null }[];
  shopGstin?: string | null;
  // The supplier already chosen on the form, if any -- used to look up
  // (and, after a successful scan, save back) that supplier's saved
  // column-position template, so a later bill from them still parses
  // even if its header isn't cleanly machine-findable.
  supplierId?: number | "";
  onParsed: (parsed: ParsedBill) => void;
  onSupplierDetected?: (supplierId: number) => void;
}) {
  const { t } = useTranslation();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [progressLabel, setProgressLabel] = useState("");
  const [error, setError] = useState("");
  const [lastResult, setLastResult] = useState<ParsedBill | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewIsPdf, setPreviewIsPdf] = useState(false);
  const [supplierDetected, setSupplierDetected] = useState(false);

  async function fetchTemplate(id: number): Promise<ScanTemplate | null> {
    try {
      const t = await api.get<any>(`/api/suppliers/${id}/scan-template`);
      return { qtyXFrac: t.qty_x_frac, rateXFrac: t.rate_x_frac, amountXFrac: t.amount_x_frac };
    } catch {
      return null; // no template saved yet for this supplier -- not an error
    }
  }

  async function saveTemplate(id: number, template: ScanTemplate) {
    await api
      .put(`/api/suppliers/${id}/scan-template`, {
        qty_x_frac: template.qtyXFrac,
        rate_x_frac: template.rateXFrac,
        amount_x_frac: template.amountXFrac,
      })
      .catch(() => {}); // best-effort -- never blocks the scan the operator is waiting on
  }

  async function runOcr(file: File) {
    setError("");
    setLastResult(null);
    setSupplierDetected(false);
    setBusy(true);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(URL.createObjectURL(file));
    setPreviewIsPdf(file.type === "application/pdf");
    try {
      const existingTemplate = supplierId ? await fetchTemplate(Number(supplierId)) : null;
      const ocr = await scanBillFile(file, (p) => setProgressLabel(`${p.stage}… ${p.pct}%`));
      const parsed = parseBillOcr(ocr, products, shopGstin, existingTemplate);
      if (parsed.items.length === 0) {
        setError(t("scanBill.noItemsFound"));
      } else {
        setLastResult(parsed);
        onParsed(parsed);
        let matchedSupplierId = supplierId ? Number(supplierId) : null;
        if (parsed.supplierGstin && suppliers && onSupplierDetected) {
          const match = suppliers.find((s) => s.gstin && s.gstin.toUpperCase() === parsed.supplierGstin);
          if (match) {
            onSupplierDetected(match.id);
            setSupplierDetected(true);
            matchedSupplierId = match.id;
          }
        }
        // Only a fresh, header-based detection is worth remembering -- the
        // template-fallback path (used when this bill's own header wasn't
        // found) returns null here precisely so it never overwrites a
        // previously good template with nothing.
        if (matchedSupplierId && parsed.detectedTemplate) {
          await saveTemplate(matchedSupplierId, parsed.detectedTemplate);
        }
      }
    } catch (e: any) {
      setError(e?.message || t("scanBill.scanFailed"));
    } finally {
      setBusy(false);
      setProgressLabel("");
    }
  }

  async function takePhoto() {
    setError("");
    try {
      const photo = await Camera.getPhoto({
        resultType: CameraResultType.DataUrl,
        source: CameraSource.Camera,
        quality: 85,
        saveToGallery: false,
      });
      if (!photo.dataUrl) return;
      await runOcr(dataUrlToFile(photo.dataUrl, "bill-photo.jpeg"));
    } catch (e: any) {
      // The user cancelling the camera isn't an error worth showing.
      if (e?.message && !/cancel/i.test(e.message)) setError(e.message);
    }
  }

  return (
    <div className="pk-card" style={{ background: "var(--pk-teal-light)", marginBottom: 14 }}>
      <div className="pk-card-title" style={{ margin: 0 }}>
        {t("scanBill.title")}
      </div>
      <p style={{ fontSize: 12, color: "var(--pk-text-muted)", marginTop: 4 }}>{t("scanBill.hint")}</p>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*,application/pdf"
          style={{ display: "none" }}
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) runOcr(file);
          }}
        />
        <button className="pk-btn secondary" type="button" disabled={busy} onClick={() => fileInputRef.current?.click()}>
          {t("scanBill.uploadButton")}
        </button>
        {isNativeAndroid() && (
          <button className="pk-btn secondary" type="button" disabled={busy} onClick={takePhoto}>
            {t("scanBill.cameraButton")}
          </button>
        )}
      </div>

      {busy && <div style={{ marginTop: 8, fontSize: 12.5 }}>{progressLabel || t("scanBill.reading")}</div>}
      {error && <div style={{ marginTop: 8, fontSize: 12.5, color: "var(--pk-danger)" }}>{error}</div>}
      {lastResult && (
        <div style={{ marginTop: 8, fontSize: 12.5, color: "var(--pk-text-muted)" }}>
          {t("scanBill.found", { count: lastResult.items.length })}
          {supplierDetected && <div>{t("scanBill.supplierDetected")}</div>}
          {lastResult.poNumber && <div>{t("scanBill.poNumber", { po: lastResult.poNumber })}</div>}
          {lastResult.grandTotalPaise != null && (
            <div>{t("scanBill.grandTotal", { amount: (lastResult.grandTotalPaise / 100).toFixed(2) })}</div>
          )}
          {totalsMismatch(lastResult.computedSubtotalPaise, lastResult.extractedSubtotalPaise) && (
            <div style={{ marginTop: 4, color: "var(--pk-danger)", fontWeight: 600 }}>
              {t("scanBill.totalsMismatch", {
                computed: (lastResult.computedSubtotalPaise / 100).toFixed(2),
                printed: ((lastResult.extractedSubtotalPaise || 0) / 100).toFixed(2),
              })}
            </div>
          )}
        </div>
      )}
      {previewUrl && (
        <details style={{ marginTop: 10 }}>
          <summary style={{ cursor: "pointer", fontSize: 12.5, color: "var(--pk-teal)" }}>
            {t("scanBill.viewOriginal")}
          </summary>
          <div style={{ marginTop: 8, maxHeight: 500, overflow: "auto", border: "1px solid var(--pk-border)", borderRadius: 6 }}>
            {previewIsPdf ? (
              <iframe src={previewUrl} title="Original bill" style={{ width: "100%", height: 500, border: "none" }} />
            ) : (
              <img src={previewUrl} alt="Original bill" style={{ width: "100%", display: "block" }} />
            )}
          </div>
        </details>
      )}
    </div>
  );
}
