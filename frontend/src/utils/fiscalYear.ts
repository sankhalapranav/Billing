/** April-start financial year, matching the backend's own
 * app/services/ledger.py::current_financial_year() (and the reference
 * recording's "Year starts in April" Settings rule). */
export function currentFinancialYear(): string {
  const today = new Date();
  const startYear = today.getMonth() + 1 >= 4 ? today.getFullYear() : today.getFullYear() - 1;
  return `${startYear}-${String(startYear + 1).slice(-2)}`;
}

/** A handful of years around the current one, newest first, for a
 * financial-year picker. */
export function financialYearOptions(count = 5): string[] {
  const current = currentFinancialYear();
  const startYear = Number(current.split("-")[0]);
  const years: string[] = [];
  for (let i = 0; i < count; i++) {
    const y = startYear - i;
    years.push(`${y}-${String(y + 1).slice(-2)}`);
  }
  return years;
}
