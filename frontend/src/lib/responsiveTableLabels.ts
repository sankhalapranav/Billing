// Below the mobile breakpoint (see index.css), a .pk-table with a single
// header row is stacked into one card per row (label: value, vertically)
// instead of squeezing every column side by side -- the actual fix for
// "always scrolling left/right" on a phone, since a 5-7 column table
// never fits a phone's width no matter how small the padding gets.
//
// This needs each cell to know its own column's header text (CSS alone
// can't read "the 3rd <th>'s words" into a ::before on the 3rd <td> of
// every row), so this sets a data-label attribute from the table's own
// header -- once per table, no per-page markup changes anywhere that
// already uses className="pk-table". A table whose header has more than
// one <tr> (a grouped/matrix header -- Stock Book, the Purchase
// register) is left exactly as it was: those compare columns side by
// side on purpose, and stacking would make them harder to read, not
// easier, so they keep the existing contained-horizontal-scroll behaviour.
function labelTable(table: HTMLTableElement): void {
  const theadRows = table.querySelectorAll(":scope > thead > tr");
  if (theadRows.length === 0) return;
  if (theadRows.length > 1) {
    table.classList.add("pk-table-grouped-header");
    return;
  }
  table.classList.remove("pk-table-grouped-header");
  const headers = Array.from(theadRows[0].children).map((th) => th.textContent?.trim() || "");
  table.querySelectorAll(":scope > tbody > tr").forEach((tr) => {
    Array.from(tr.children).forEach((cell, i) => {
      const label = headers[i];
      if (label) cell.setAttribute("data-label", label);
      else cell.removeAttribute("data-label");
    });
  });
}

function labelAll(): void {
  document.querySelectorAll<HTMLTableElement>("table.pk-table").forEach(labelTable);
}

let scheduled = false;
function scheduleLabelAll(): void {
  if (scheduled) return;
  scheduled = true;
  requestAnimationFrame(() => {
    scheduled = false;
    labelAll();
  });
}

let started = false;
export function startResponsiveTableLabels(): void {
  if (started) return;
  started = true;
  labelAll();
  // Coalesced via rAF: a page re-rendering a table on every keystroke
  // (an editable item table) would otherwise re-run this on every single
  // DOM mutation instead of once per actual frame.
  new MutationObserver(scheduleLabelAll).observe(document.body, { childList: true, subtree: true, characterData: true });
}
