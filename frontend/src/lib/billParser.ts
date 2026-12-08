// Turns OCR'd bill lines into a best-guess set of line items (+ bill
// no./date), for the operator to review and correct in the Add Bill form
// -- never saved as-is.
//
// First attempt (plain-text, "last 2-3 numbers on a line = qty/rate/
// amount") only works on a simple single-column bill. Tested against two
// real supplier GST tax invoices (SAP-generated, 8-11 columns each,
// descriptions wrapping onto their own line), it picked up nothing but
// noise from the address/GSTIN/bank-details blocks -- those lines also
// end in a couple of numbers, and a real item's own numbers often don't
// even share a line with its description.
//
// This version uses each word's actual x-position instead: find the
// header row ("Description ... Qty ... Rate ... Amount"), use its words'
// positions as real column anchors, then for every line read whichever
// number sits closest to each anchor -- so a line with 10 numeric
// columns still has its Qty and Rate picked out by where they sit, not
// by counting backwards from the end of the line. A wrapped description
// (second line, no numbers) is carried forward and attached to the next
// line that actually has a quantity under it.
import type { OcrLine, OcrWord } from "./billOcr";

export interface ParsedBillItem {
  description: string;
  quantity: number | null;
  ratePaise: number | null;
  matchedProductId: number | null;
  matchConfidence: number; // 0..1, purely for the UI to flag low-confidence matches
}

export interface ParsedBill {
  billNo: string | null;
  billDate: string | null; // YYYY-MM-DD
  supplierGstin: string | null;
  items: ParsedBillItem[];
}

export interface ProductChoice {
  id: number;
  label: string; // "Category — Size Spec", what the dropdown shows
}

const TOTAL_LINE_WORDS = /\b(total|subtotal|grand total|sub total|amount payable|net amount|balance due|terms|bank)\b/i;

function normalize(s: string): string[] {
  return s
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .split(/\s+/)
    .filter(Boolean);
}

function bestProductMatch(description: string, products: ProductChoice[]): { id: number | null; score: number } {
  const descTokens = new Set(normalize(description));
  if (descTokens.size === 0 || products.length === 0) return { id: null, score: 0 };

  let best: { id: number | null; score: number } = { id: null, score: 0 };
  for (const p of products) {
    const labelTokens = normalize(p.label);
    if (labelTokens.length === 0) continue;
    const overlap = labelTokens.filter((t) => descTokens.has(t)).length;
    const score = overlap / Math.max(descTokens.size, labelTokens.length);
    if (score > best.score) best = { id: p.id, score };
  }
  return best;
}

function parseNumber(raw: string): number | null {
  const cleaned = raw.replace(/,/g, "");
  const n = parseFloat(cleaned);
  return Number.isFinite(n) ? n : null;
}

const NUMERIC_WORD = /^\d[\d,]*(?:\.\d+)?$/;

function extractDate(text: string): string | null {
  const m = text.match(/\b(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{2,4})\b/);
  if (!m) return null;
  let [, d, mo, y] = m;
  if (y.length === 2) y = (Number(y) > 50 ? "19" : "20") + y;
  const dd = d.padStart(2, "0");
  const mm = mo.padStart(2, "0");
  if (Number(mm) > 12 || Number(dd) > 31) return null;
  return `${y}-${mm}-${dd}`;
}

function extractBillNo(text: string): string | null {
  const m = text.match(/\b(?:bill|invoice)\s*(?:no\.?|number|#)?\s*[:\-]?\s*([A-Za-z0-9\/\-]{4,20})/i);
  return m && m[1].replace(/[^A-Za-z0-9]/g, "").length >= 3 ? m[1] : null;
}

const GSTIN_PATTERN = /\b\d{2}[A-Z]{5}\d{4}[A-Z]\d[A-Z\d]Z[A-Z\d]\b/g;

// A bill prints both the supplier's own GSTIN and the shop's (as buyer/
// consignee) -- excluding the shop's own (from Settings) is what tells
// the two apart, since nothing about the pattern itself does.
export function extractSupplierGstin(text: string, shopGstin: string | null | undefined): string | null {
  const matches = [...text.toUpperCase().matchAll(GSTIN_PATTERN)].map((m) => m[0]);
  return matches.find((g) => g !== (shopGstin || "").toUpperCase()) || null;
}

// --- Column-anchored table parsing -----------------------------------

const QTY_KEYWORDS = ["QTY", "QUANTITY"];
const RATE_KEYWORDS = ["RATE", "PRICE"];
const AMOUNT_KEYWORDS = ["AMOUNT", "AMT"];

function wordKey(w: OcrWord): string {
  return w.text.toUpperCase().replace(/[^A-Z]/g, "");
}

// A column header printed as "Total\nQty." wraps onto two lines in the
// source document -- its own text line only ever has "Qty.", never
// "Rate"/"Amount" too, so a single-line check never finds it (confirmed
// on the Paragon invoice: "...Unit Total Rate Total Amt." sits on one
// line, "Qty." on the very next). Tried smallest-window-first at each
// position, so a bill whose header really is one clean line (Rainmaker)
// still matches on the first line, not a coincidentally-matching block
// further down the page.
function findHeaderBlock(lines: OcrLine[]): { words: OcrWord[]; endIdx: number } | null {
  for (let i = 0; i < lines.length; i++) {
    for (let w = 1; w <= 3 && i + w <= lines.length; w++) {
      const block = lines.slice(i, i + w);
      const upper = block.map((l) => l.text).join(" ").toUpperCase();
      const hasQty = QTY_KEYWORDS.some((k) => upper.includes(k));
      const hasRate = RATE_KEYWORDS.some((k) => upper.includes(k));
      const hasAmount = AMOUNT_KEYWORDS.some((k) => upper.includes(k));
      if (hasQty && (hasRate || hasAmount)) {
        return { words: block.flatMap((l) => l.words), endIdx: i + w - 1 };
      }
    }
  }
  return null;
}

function columnAnchorX(headerWords: OcrWord[], keywords: string[]): number | null {
  for (const w of headerWords) {
    const key = wordKey(w);
    if (key && keywords.some((k) => key === k || key.includes(k))) {
      return (w.x0 + w.x1) / 2;
    }
  }
  return null;
}

// Among this line's numeric words (excluding any already claimed by
// another column on this same line), picks the one closest to `anchorX`
// -- this is what lets "...20.00  5.00  1,61,760.00" resolve to the
// right column instead of just grabbing the last two numbers.
function nearestNumericWord(line: OcrLine, anchorX: number | null, tolerance: number, claimed: Set<OcrWord>): OcrWord | null {
  if (anchorX == null) return null;
  let best: OcrWord | null = null;
  let bestDist = Infinity;
  for (const w of line.words) {
    if (claimed.has(w) || !NUMERIC_WORD.test(w.text)) continue;
    const center = (w.x0 + w.x1) / 2;
    const dist = Math.abs(center - anchorX);
    if (dist < bestDist && dist <= tolerance) {
      best = w;
      bestDist = dist;
    }
  }
  return best;
}

function parseTable(lines: OcrLine[], products: ProductChoice[]): ParsedBillItem[] | null {
  const headerBlock = findHeaderBlock(lines);
  if (!headerBlock) return null;
  const headerIdx = headerBlock.endIdx;

  const qtyX = columnAnchorX(headerBlock.words, QTY_KEYWORDS);
  const rateX = columnAnchorX(headerBlock.words, RATE_KEYWORDS);
  const amountX = columnAnchorX(headerBlock.words, AMOUNT_KEYWORDS);
  if (qtyX == null) return null; // no usable Qty column -- nothing to anchor on

  const anchors = [qtyX, rateX, amountX].filter((x): x is number => x != null).sort((a, b) => a - b);
  let tolerance = 120;
  for (let i = 1; i < anchors.length; i++) tolerance = Math.min(tolerance, (anchors[i] - anchors[i - 1]) / 2);
  tolerance = Math.max(40, tolerance);

  let endIdx = lines.length;
  for (let i = headerIdx + 1; i < lines.length; i++) {
    if (TOTAL_LINE_WORDS.test(lines[i].text)) {
      endIdx = i;
      break;
    }
  }

  const items: ParsedBillItem[] = [];
  let pendingDescription = "";
  let pendingQty: number | null = null;
  let pendingRate: number | null = null;

  const flush = () => {
    const description = pendingDescription.replace(/^\d{1,3}\s+/, "").trim(); // drop a leading Sr.No.
    if (pendingQty != null && description.replace(/[^a-zA-Z]/g, "").length >= 3) {
      const match = bestProductMatch(description, products);
      items.push({
        description,
        quantity: pendingQty,
        ratePaise: pendingRate != null ? Math.round(pendingRate * 100) : null,
        matchedProductId: match.score >= 0.34 ? match.id : null,
        matchConfidence: match.score,
      });
    }
    pendingDescription = "";
    pendingQty = null;
    pendingRate = null;
  };

  for (let i = headerIdx + 1; i < endIdx; i++) {
    const line = lines[i];
    const claimed = new Set<OcrWord>();
    const qtyWord = nearestNumericWord(line, qtyX, tolerance, claimed);
    if (qtyWord) claimed.add(qtyWord);
    const rateWord = nearestNumericWord(line, rateX, tolerance, claimed);
    if (rateWord) claimed.add(rateWord);
    const amountWord = nearestNumericWord(line, amountX, tolerance, claimed);
    if (amountWord) claimed.add(amountWord);

    const qtyVal = qtyWord ? parseNumber(qtyWord.text) : null;
    const rateVal = rateWord ? parseNumber(rateWord.text) : null;

    // A new item's quantity showing up before the pending one ever got a
    // rate -- cut losses on the pending one rather than merging two
    // unrelated items together.
    if (qtyVal != null && pendingQty != null) flush();

    const descText = line.words
      .filter((w) => !claimed.has(w) && !NUMERIC_WORD.test(w.text))
      .map((w) => w.text)
      .join(" ")
      .trim();
    if (descText) pendingDescription = (pendingDescription + " " + descText).trim();
    if (qtyVal != null) pendingQty = qtyVal;
    if (rateVal != null) pendingRate = rateVal;

    if (pendingQty != null && pendingRate != null) flush();
  }
  flush();

  return items;
}

// --- Fallback for a bill with no clear tabular header -----------------

const HEADER_LINE_WORDS = /\b(sr\.?\s*no|description|particulars|item|qty|quantity|rate|amount|unit)\b.*\b(qty|quantity|rate|amount)\b/i;
const NUMBER_TOKEN = /\d[\d,]*(?:\.\d+)?/g;

function parseFlatText(rawText: string, products: ProductChoice[]): ParsedBillItem[] {
  const lines = rawText
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);

  const items: ParsedBillItem[] = [];
  for (const line of lines) {
    if (TOTAL_LINE_WORDS.test(line) || HEADER_LINE_WORDS.test(line)) continue;

    const numberMatches = [...line.matchAll(NUMBER_TOKEN)];
    if (numberMatches.length < 2) continue;

    const description = line.slice(0, numberMatches[0].index).trim();
    if (description.replace(/[^a-zA-Z]/g, "").length < 3) continue;

    const numbers = numberMatches.map((m) => parseNumber(m[0])!);
    let quantity: number | null;
    let rate: number | null;
    if (numbers.length >= 3) {
      quantity = numbers[numbers.length - 3];
      rate = numbers[numbers.length - 2];
    } else {
      quantity = numbers[numbers.length - 2];
      const amount = numbers[numbers.length - 1];
      rate = quantity ? Math.round((amount / quantity) * 100) / 100 : null;
    }
    if (!quantity || quantity <= 0) continue;

    const match = bestProductMatch(description, products);
    items.push({
      description,
      quantity,
      ratePaise: rate != null ? Math.round(rate * 100) : null,
      matchedProductId: match.score >= 0.34 ? match.id : null,
      matchConfidence: match.score,
    });
  }
  return items;
}

export function parseBillOcr(
  ocr: { text: string; lines: OcrLine[] },
  products: ProductChoice[],
  shopGstin?: string | null
): ParsedBill {
  const items = parseTable(ocr.lines, products) ?? parseFlatText(ocr.text, products);
  return {
    billNo: extractBillNo(ocr.text),
    billDate: extractDate(ocr.text),
    supplierGstin: extractSupplierGstin(ocr.text, shopGstin),
    items,
  };
}
