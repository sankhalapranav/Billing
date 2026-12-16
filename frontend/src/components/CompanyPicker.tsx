import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

type Company = { id: number; name: string };

// The Purchase/Sales/Stock Book registers are all keyed off an
// Authorised Manufacturing Company. This used to let an operator type
// any name right here and create a brand-new, unauthorised company on
// the spot -- the exact bypass of the "maximum 2 manufacturers per
// GSTIN" rule the manufacturer-master/authorisation workflow exists to
// close (see MANUFACTURER_AND_GST_CONFIGURATION.md). A company is now
// only ever added via Settings -> "Manufacturers & Districts for
// Scheme Filing" (search the shared master, or request a new one for
// Super Admin review) -- this control just links there instead of
// creating anything itself.
export function CompanyPicker({
  companies,
  value,
  onChange,
}: {
  companies: Company[];
  value: number | "";
  onChange: (id: number | "") => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="pk-field">
      <label>{t("common.authorisedCompany")}</label>
      <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
        <select value={value} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : "")} style={{ flex: 1 }}>
          <option value="">{companies.length ? t("common.selectCompany") : t("common.noCompaniesYet")}</option>
          {companies.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <Link to="/settings" className="pk-btn secondary" style={{ whiteSpace: "nowrap" }}>
          {t("common.manageManufacturers")}
        </Link>
      </div>
    </div>
  );
}
