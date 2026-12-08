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

export interface ScanTemplate {
  qtyXFrac: number;
  rateXFrac: number | null;
  amountXFrac: number | null;
}

export interface ParsedBill {
  billNo: string | null;
  billDate: string | null; // YYYY-MM-DD
  supplierGstin: string | null;
  poNumber: string | null;
  roundOffPaise: number | null;
  grandTotalPaise: number | null;
  // The bill's own printed subtotal/taxable value, vs. what summing the
  // parsed items (qty x rate, less any per-line Disc.% this invoice
  // itself prints) comes to -- two real supplier invoices this was
  // tested against print that figure under different labels ("Taxable
  // Amount" vs "Sub Total Amt."), so this is a best-effort match, never
  // a guarantee every invoice format is covered.
  extractedSubtotalPaise: number | null;
  computedSubtotalPaise: number;
  items: ParsedBillItem[];
  // Only set when the item-table header was actually found this time
  // (never from the template-fallback path) -- the caller persists this
  // per supplier so a future bill from them can fall back to it if its
  // own header ever isn't cleanly machine-findable.
  detectedTemplate: ScanTemplate | null;
}

export interface ProductChoice {
  id: number;
  label: string; // "Category — Size Spec", what the dropdown shows
}

const TOTAL_LINE_WORDS = /\b(total|subtotal|grand total|sub total|amount payable|net amount|balance due|terms|bank)\b/i;

// A supplier's own wording often runs a size straight into its unit with
// no space ("63mmx4kg Pvc Pipe", confirmed on a real pipe-supplier
// invoice), while the shop's own catalog spells the same product out
// with spaces ("63mm X 4 KG"). Token-overlap matching only works once
// both sides tokenize the same way, so a letter immediately touching a
// digit (either direction: "63mm", "mm4") is split into separate tokens
// before comparing -- this never affects a pure-digit or pure-letter
// run, only the boundary between the two, so "mm" and "63" still come
// out as their own tokens either way.
//
// The "x" dimension separator needs its own rule on top of that: in
// "63mmx4kg", the generic digit boundary already splits the trailing
// "x4" (x is a letter, 4 is a digit), but "mm" and "x" are both letters
// so nothing separates them, leaving a stray "mmx" token that matches
// neither the catalog's "mm" nor its "x". Since "x" immediately before a
// digit is always this multiplier, not a letter that happens to start a
// word, it's split off first.
function normalize(s: string): string[] {
  return s
    .toLowerCase()
    .replace(/([a-z])x(\d)/g, "$1 x $2")
    .replace(/([a-z])(\d)/g, "$1 $2")
    .replace(/(\d)([a-z])/g, "$1 $2")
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

// A bill number always has at least one digit -- "bill"/"invoice" alone
// is too loose a keyword to anchor on, since it's often followed by other
// words before the real number (confirmed on real invoices: "Invoice No.
// NAMRATA-1229 ... Original For Recipient" matched "Original", and "Tax
// Invoice - Credit Memo 7423" matched "Credit" -- both pure-letter words
// with no digit). Scanning forward for the first digit-bearing token
// skips both false matches without special-casing every supplier's own
// wording for "No."/"Credit Memo"/etc.
//
// Two tiers, tried in order:
//  1) An explicit "Invoice No."/"Bill Number" label, allowed to cross one
//     line break -- a grid-laid-out header often prints "Invoice No. :
//     Date :" as its own label row, with the actual values only on the
//     next line down (confirmed on a real Paragon invoice: "Invoice No.
//     : Date :\nPushkar Irrigation MH/26-27/1229 07/11/2026"). This tier
//     is deliberately strict (requires the label, not just the bare
//     word) so it doesn't also match a generic "Tax Invoice" document
//     title several lines above the real field and then wander into
//     unrelated text below it (confirmed on a real Rainmaker invoice,
//     whose letterhead reads "...PIPE DIVISION Tax Invoice" with no
//     "No." attached, followed by an unrelated "Survey No. 73, 74...").
//  2) The bare keyword, same line only -- for an invoice with no "No."
//     label at all, just the number folded straight into the title
//     (confirmed on a real invoice reading "Tax Invoice - Credit Memo
//     7423", where 7423 *is* the invoice number). Restricted to one line
//     since, without the label's anchor, crossing a line break risks
//     exactly the false match tier 1 avoids.
function extractBillNo(text: string): string | null {
  const strict = text.match(/\b(?:bill|invoice)\s*(?:no\.?|number|#)\b[\s\S]{0,70}?\b([A-Za-z0-9\/\-]*\d[A-Za-z0-9\/\-]*)\b/i);
  const m = strict || text.match(/\b(?:bill|invoice)\b[^\n]{0,40}?\b([A-Za-z0-9\/\-]*\d[A-Za-z0-9\/\-]*)\b/i);
  return m && m[1].replace(/[^A-Za-z0-9]/g, "").length >= 2 ? m[1] : null;
}

const GSTIN_PATTERN = /\b\d{2}[A-Z]{5}\d{4}[A-Z]\d[A-Z\d]Z[A-Z\d]\b/g;

// A bill prints both the supplier's own GSTIN and the shop's (as buyer/
// consignee) -- excluding the shop's own (from Settings) is what tells
// the two apart, since nothing about the pattern itself does.
export function extractSupplierGstin(text: string, shopGstin: string | null | undefined): string | null {
  const matches = [...text.toUpperCase().matchAll(GSTIN_PATTERN)].map((m) => m[0]);
  return matches.find((g) => g !== (shopGstin || "").toUpperCase()) || null;
}

function extractPoNumber(text: string): string | null {
  const m = text.match(/\b(?:p\.?\s*o\.?\s*no\.?|purchase\s*order(?:\s*no\.?|\s*number)?|sales\s*order(?:\s*no\.?|\s*number)?)\s*[:\-]?\s*([A-Za-z0-9\/\-]{3,20})/i);
  return m ? m[1] : null;
}

function extractRoundOff(text: string): number | null {
  const m = text.match(/\bround(?:ing)?(?:\s*off)?\b\s*(?:\([-+]\))?\s*[:\-]?\s*(-?[\d,]*\.?\d+)/i);
  return m ? parseNumber(m[1]) : null;
}

// The final amount payable -- taken as the *last* such keyword match in
// the document, since a bill prints this once, at the very end, after
// any earlier subtotal the item table itself shows.
function extractGrandTotal(text: string): number | null {
  const matches = [...text.matchAll(/\b(?:net amount|grand total|total amount|amount payable)\b\s*(?:rs\.?)?\s*[:\-]?\s*([\d,]*\.?\d+)/gi)];
  if (matches.length === 0) return null;
  return parseNumber(matches[matches.length - 1][1]);
}

// The bill's own pre-GST subtotal, used only to sanity-check the parsed
// items against -- see ParsedBill.extractedSubtotalPaise's own comment
// for why this is best-effort, not a guarantee.
function extractPrintedSubtotal(text: string): number | null {
  const matches = [...text.matchAll(/\b(?:sub\s*total(?:\s*amt\.?)?|taxable\s*(?:value|amount)|total\s*assessable\s*value)\b\s*(?:rs\.?)?\s*[:\-]?\s*([\d,]*\.?\d+)/gi)];
  if (matches.length === 0) return null;
  return parseNumber(matches[0][1]);
}

// --- Column-anchored table parsing -----------------------------------

const QTY_KEYWORDS = ["QTY", "QUANTITY"];
const RATE_KEYWORDS = ["RATE", "PRICE"];
const AMOUNT_KEYWORDS = ["AMOUNT", "AMT"];
const DISC_KEYWORDS = ["DISC", "DISCOUNT"];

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

interface TableParseResult {
  items: ParsedBillItem[];
  computedSubtotalPaise: number;
  detectedTemplate: ScanTemplate | null;
}

function parseTable(
  lines: OcrLine[],
  products: ProductChoice[],
  pageWidth: number,
  template: ScanTemplate | null
): TableParseResult | null {
  const headerBlock = findHeaderBlock(lines);

  let qtyX: number | null;
  let rateX: number | null;
  let amountX: number | null;
  let discX: number | null = null;
  let startIdx: number;
  let detectedTemplate: ScanTemplate | null = null;

  if (headerBlock) {
    qtyX = columnAnchorX(headerBlock.words, QTY_KEYWORDS);
    rateX = columnAnchorX(headerBlock.words, RATE_KEYWORDS);
    amountX = columnAnchorX(headerBlock.words, AMOUNT_KEYWORDS);
    discX = columnAnchorX(headerBlock.words, DISC_KEYWORDS);
    startIdx = headerBlock.endIdx + 1;
    if (qtyX != null && pageWidth > 0) {
      detectedTemplate = {
        qtyXFrac: qtyX / pageWidth,
        rateXFrac: rateX != null ? rateX / pageWidth : null,
        amountXFrac: amountX != null ? amountX / pageWidth : null,
      };
    }
  } else if (template) {
    // No machine-findable header this time (an inconsistent wording, or
    // a noisier text layer) -- fall back to this supplier's last-known
    // column positions rather than give up and dump the whole document
    // into the far less reliable no-header heuristic.
    qtyX = template.qtyXFrac * pageWidth;
    rateX = template.rateXFrac != null ? template.rateXFrac * pageWidth : null;
    amountX = template.amountXFrac != null ? template.amountXFrac * pageWidth : null;
    startIdx = 0;
  } else {
    return null;
  }
  if (qtyX == null) return null; // no usable Qty column -- nothing to anchor on

  const anchors = [qtyX, rateX, amountX, discX].filter((x): x is number => x != null).sort((a, b) => a - b);
  let tolerance = 120;
  for (let i = 1; i < anchors.length; i++) tolerance = Math.min(tolerance, (anchors[i] - anchors[i - 1]) / 2);
  tolerance = Math.max(40, tolerance);

  let endIdx = lines.length;
  for (let i = startIdx; i < lines.length; i++) {
    if (TOTAL_LINE_WORDS.test(lines[i].text)) {
      endIdx = i;
      break;
    }
  }

  const items: ParsedBillItem[] = [];
  let computedSubtotalPaise = 0;
  let pendingDescription = "";
  let pendingQty: number | null = null;
  let pendingRate: number | null = null;
  let pendingDisc: number | null = null;

  const flush = () => {
    const description = pendingDescription.replace(/^\d{1,3}\s+/, "").trim(); // drop a leading Sr.No.
    if (pendingQty != null && description.replace(/[^a-zA-Z]/g, "").length >= 3) {
      const match = bestProductMatch(description, products);
      // A per-line Disc.% (some GST invoices apply it per item, not just
      // once on the whole bill) is folded straight into the recorded
      // rate -- the shop's stock-in rate should be what was actually
      // paid per unit, same as the invoice's own Amount column, not the
      // pre-discount unit price next to it.
      const effectiveRate = pendingRate != null && pendingDisc != null ? pendingRate * (1 - pendingDisc / 100) : pendingRate;
      const ratePaise = effectiveRate != null ? Math.round(effectiveRate * 100) : null;
      if (ratePaise != null) computedSubtotalPaise += Math.round(pendingQty * ratePaise);
      items.push({
        description,
        quantity: pendingQty,
        ratePaise,
        matchedProductId: match.score >= 0.34 ? match.id : null,
        matchConfidence: match.score,
      });
    }
    pendingDescription = "";
    pendingQty = null;
    pendingRate = null;
    pendingDisc = null;
  };

  for (let i = startIdx; i < endIdx; i++) {
    const line = lines[i];
    const claimed = new Set<OcrWord>();
    const qtyWord = nearestNumericWord(line, qtyX, tolerance, claimed);
    if (qtyWord) claimed.add(qtyWord);
    const rateWord = nearestNumericWord(line, rateX, tolerance, claimed);
    if (rateWord) claimed.add(rateWord);
    const discWord = nearestNumericWord(line, discX, tolerance, claimed);
    if (discWord) claimed.add(discWord);
    const amountWord = nearestNumericWord(line, amountX, tolerance, claimed);
    if (amountWord) claimed.add(amountWord);

    const qtyVal = qtyWord ? parseNumber(qtyWord.text) : null;
    const rateVal = rateWord ? parseNumber(rateWord.text) : null;
    const discVal = discWord ? parseNumber(discWord.text) : null;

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
    if (discVal != null) pendingDisc = discVal;

    if (pendingQty != null && pendingRate != null) flush();
  }
  flush();

  return { items, computedSubtotalPaise, detectedTemplate };
}

// --- Fallback for a bill with no clear tabular header -----------------

const HEADER_LINE_WORDS = /\b(sr\.?\s*no|description|particulars|item|qty|quantity|rate|amount|unit)\b.*\b(qty|quantity|rate|amount)\b/i;
const NUMBER_TOKEN = /\d[\d,]*(?:\.\d+)?/g;

function parseFlatText(rawText: string, products: ProductChoice[]): { items: ParsedBillItem[]; computedSubtotalPaise: number } {
  const lines = rawText
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);

  const items: ParsedBillItem[] = [];
  let computedSubtotalPaise = 0;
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
    const ratePaise = rate != null ? Math.round(rate * 100) : null;
    if (ratePaise != null) computedSubtotalPaise += Math.round(quantity * ratePaise);
    items.push({
      description,
      quantity,
      ratePaise,
      matchedProductId: match.score >= 0.34 ? match.id : null,
      matchConfidence: match.score,
    });
  }
  return { items, computedSubtotalPaise };
}

export function parseBillOcr(
  ocr: { text: string; lines: OcrLine[]; pageWidth: number },
  products: ProductChoice[],
  shopGstin?: string | null,
  existingTemplate?: ScanTemplate | null
): ParsedBill {
  const tableResult = parseTable(ocr.lines, products, ocr.pageWidth, existingTemplate ?? null);
  const { items, computedSubtotalPaise, detectedTemplate } = tableResult ?? {
    ...parseFlatText(ocr.text, products),
    detectedTemplate: null,
  };

  return {
    billNo: extractBillNo(ocr.text),
    billDate: extractDate(ocr.text),
    supplierGstin: extractSupplierGstin(ocr.text, shopGstin),
    poNumber: extractPoNumber(ocr.text),
    roundOffPaise: (() => {
      const r = extractRoundOff(ocr.text);
      return r != null ? Math.round(r * 100) : null;
    })(),
    grandTotalPaise: (() => {
      const g = extractGrandTotal(ocr.text);
      return g != null ? Math.round(g * 100) : null;
    })(),
    extractedSubtotalPaise: (() => {
      const s = extractPrintedSubtotal(ocr.text);
      return s != null ? Math.round(s * 100) : null;
    })(),
    computedSubtotalPaise,
    items,
    detectedTemplate,
  };
}
