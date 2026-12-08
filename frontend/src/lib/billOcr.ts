// Turns a photographed/scanned purchase bill into plain text, so
// billParser.ts can pick line items out of it. Runs entirely in the
// browser (Tesseract.js, WebAssembly) -- no server-side OCR, no API key,
// no per-scan cost, matching the shop's choice of the free OCR option
// over a paid vision API.
//
// Tesseract.js defaults to fetching its worker script, WASM core and
// English language data from a CDN (jsdelivr) the first time it runs --
// fine on an ordinary connection, but a dead end on a restrictive
// network, and one more thing that can quietly stop working for a shop
// on patchy rural internet. All three are bundled here instead
// (public/tesseract/, ~9.5MB, shipped as part of the app -- in the
// Android build that means inside the APK itself), so a scan works
// completely offline, matching the rest of the app's offline-first
// design, not just when the CDN happens to be reachable.
import { createWorker } from "tesseract.js";
import * as pdfjsLib from "pdfjs-dist";

pdfjsLib.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).href;

export type OcrProgress = { stage: string; pct: number };

// One OCR'd text line, with each word's horizontal position -- this is
// what billParser.ts uses to tell which *column* a number actually sits
// under (Qty vs Rate vs Disc% vs Amount, ...) instead of guessing from
// how many numbers happen to trail the line. y0 is offset to stay
// monotonically increasing across pages, so lines from a 2-page bill
// still sort into one reading order.
export interface OcrWord {
  text: string;
  x0: number;
  x1: number;
}
export interface OcrLine {
  text: string;
  y0: number;
  y1: number;
  words: OcrWord[];
}

// A digitally-generated PDF (an ERP/accounting system's own printed
// invoice, as opposed to a photographed/scanned paper bill) already
// carries its text as real characters with exact positions -- reading
// that directly has zero character-recognition error, is far faster
// than OCR, and is exactly what both real supplier invoices this was
// tested against turned out to be. OCR is only actually needed for a
// photographed bill or a scanned image-only PDF, so this is tried first
// and OCR (scanBillFile below) is the fallback, not the default.
async function extractPdfTextLayer(file: File): Promise<{ text: string; lines: OcrLine[]; pageWidth: number } | null> {
  const buf = await file.arrayBuffer();
  const pdf = await pdfjsLib.getDocument({ data: buf }).promise;
  const pageCount = Math.min(pdf.numPages, 5);

  const allLines: OcrLine[] = [];
  let combinedText = "";
  let yOffset = 0;
  let pageWidth = 0;

  for (let i = 1; i <= pageCount; i++) {
    const page = await pdf.getPage(i);
    const viewport = page.getViewport({ scale: 2.0 }); // same scale as the OCR image path, so tuning (tolerances) stays comparable
    if (i === 1) pageWidth = viewport.width;
    const content = await page.getTextContent();

    // Raw items aren't grouped into rows -- cluster them by vertical
    // position first (same baseline => same visual line), the same idea
    // Tesseract's own line segmentation gives the OCR path.
    type Positioned = { text: string; x0: number; x1: number; y0: number; y1: number };
    const positioned: Positioned[] = [];
    for (const item of content.items as any[]) {
      const str: string = item.str;
      if (!str || !str.trim()) continue;
      const combined = pdfjsLib.Util.transform(viewport.transform, item.transform);
      const x0 = combined[4];
      const y1 = combined[5]; // baseline, in viewport (top-down) pixels
      const widthPx = item.width * viewport.scale;
      const heightPx = (item.height || 10) * viewport.scale;
      const y0 = y1 - heightPx;
      // Split multi-word items into separate words, spreading their
      // x-range proportionally by character count -- good enough for
      // column matching without needing per-character positions.
      const words = str.split(/(\s+)/).filter((w) => w.trim());
      let charOffset = 0;
      for (const w of words) {
        const startFrac = charOffset / str.length;
        charOffset += w.length;
        const idx = str.indexOf(w, Math.max(0, charOffset - w.length - 1));
        const endFrac = (idx >= 0 ? idx + w.length : charOffset) / str.length;
        positioned.push({
          text: w,
          x0: x0 + startFrac * widthPx,
          x1: x0 + endFrac * widthPx,
          y0,
          y1,
        });
      }
    }
    positioned.sort((a, b) => a.y0 - b.y0 || a.x0 - b.x0);

    let maxY1 = 0;
    let currentLine: Positioned[] = [];
    const flushLine = () => {
      if (currentLine.length === 0) return;
      currentLine.sort((a, b) => a.x0 - b.x0);
      const y0 = Math.min(...currentLine.map((p) => p.y0)) + yOffset;
      const y1 = Math.max(...currentLine.map((p) => p.y1)) + yOffset;
      allLines.push({
        text: currentLine.map((p) => p.text).join(" "),
        y0,
        y1,
        words: currentLine.map((p) => ({ text: p.text, x0: p.x0, x1: p.x1 })),
      });
      maxY1 = Math.max(maxY1, y1 - yOffset);
      currentLine = [];
    };
    let lastY = -Infinity;
    for (const p of positioned) {
      const yCenter = (p.y0 + p.y1) / 2;
      if (currentLine.length > 0 && Math.abs(yCenter - lastY) > 8) flushLine();
      currentLine.push(p);
      lastY = yCenter;
    }
    flushLine();
    yOffset += maxY1 + 50;
  }

  // Built from allLines (sorted top-to-bottom, left-to-right), not from
  // content.items in their raw PDF content-stream order -- a form/table
  // PDF often emits text in an arbitrary internal order that has nothing
  // to do with visual layout (confirmed on a real invoice: "Invoice No."
  // and its value sat nowhere near each other in content-stream order,
  // so a regex scanning forward from "Invoice" landed on an unrelated
  // date instead). Every regex-based extraction below (bill no., date,
  // GSTIN, totals, ...) assumes "nearby in the text" means "nearby on
  // the page", which only holds once the text is in reading order.
  combinedText = allLines.map((l) => l.text).join("\n");

  // A scanned image-only PDF has an empty (or near-empty) text layer --
  // signal the caller to fall back to rendering + OCR instead.
  if (combinedText.trim().length < 40) return null;
  return { text: combinedText, lines: allLines, pageWidth };
}

async function pdfToImages(file: File): Promise<{ blobs: Blob[]; pageWidth: number }> {
  const buf = await file.arrayBuffer();
  const pdf = await pdfjsLib.getDocument({ data: buf }).promise;
  const blobs: Blob[] = [];
  // A purchase bill is rarely more than a couple of pages -- capped at 5
  // so a stray 100-page PDF someone picks by mistake doesn't lock up the
  // phone running OCR on all of it.
  const pageCount = Math.min(pdf.numPages, 5);
  let pageWidth = 0;
  for (let i = 1; i <= pageCount; i++) {
    const page = await pdf.getPage(i);
    const viewport = page.getViewport({ scale: 2.0 }); // 2x for sharper OCR input
    if (i === 1) pageWidth = viewport.width;
    const canvas = document.createElement("canvas");
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    const ctx = canvas.getContext("2d")!;
    await page.render({ canvasContext: ctx, viewport, canvas }).promise;
    const blob: Blob = await new Promise((resolve) => canvas.toBlob((b) => resolve(b!), "image/png"));
    blobs.push(blob);
  }
  return { blobs, pageWidth };
}

// Reads every page of an image or PDF file and returns its lines, each
// with its words' x-positions -- enough for billParser.ts to rebuild the
// bill's actual table columns instead of treating it as flat text. The
// plain concatenated text is returned too, for the simple single-column-
// bill fallback path.
export async function scanBillFile(
  file: File,
  onProgress?: (p: OcrProgress) => void
): Promise<{ text: string; lines: OcrLine[]; pageWidth: number }> {
  if (file.type === "application/pdf") {
    onProgress?.({ stage: "Reading PDF text", pct: 0 });
    const textLayer = await extractPdfTextLayer(file).catch(() => null);
    if (textLayer) return textLayer;
    // Falls through to OCR below -- a scanned/image-only PDF with no
    // real text layer.
  }
  let images: Blob[];
  let pageWidth: number;
  if (file.type === "application/pdf") {
    const rendered = await pdfToImages(file);
    images = rendered.blobs;
    pageWidth = rendered.pageWidth;
  } else {
    images = [file];
    const bitmap = await createImageBitmap(file);
    pageWidth = bitmap.width;
    bitmap.close();
  }

  const worker = await createWorker("eng", 1, {
    workerPath: "/tesseract/worker.min.js",
    corePath: "/tesseract/tesseract-core-lstm.wasm.js",
    langPath: "/tesseract",
    logger: (m) => {
      if (m.status === "recognizing text" && onProgress) {
        onProgress({ stage: "Reading bill", pct: Math.round(m.progress * 100) });
      }
    },
  });

  try {
    let combinedText = "";
    const allLines: OcrLine[] = [];
    let yOffset = 0;
    for (let i = 0; i < images.length; i++) {
      onProgress?.({ stage: `Reading page ${i + 1} of ${images.length}`, pct: 0 });
      const { data } = await worker.recognize(images[i], {}, { blocks: true });
      combinedText += data.text + "\n";

      let maxY1 = 0;
      for (const block of data.blocks || []) {
        for (const paragraph of block.paragraphs) {
          for (const line of paragraph.lines) {
            allLines.push({
              text: line.text,
              y0: line.bbox.y0 + yOffset,
              y1: line.bbox.y1 + yOffset,
              words: line.words.map((w) => ({ text: w.text, x0: w.bbox.x0, x1: w.bbox.x1 })),
            });
            maxY1 = Math.max(maxY1, line.bbox.y1);
          }
        }
      }
      yOffset += maxY1 + 50; // a gap so the next page's lines always sort after this one
    }
    allLines.sort((a, b) => a.y0 - b.y0);
    return { text: combinedText, lines: allLines, pageWidth };
  } finally {
    await worker.terminate();
  }
}
