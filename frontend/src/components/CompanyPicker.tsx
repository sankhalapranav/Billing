import { useTranslation } from "react-i18next";
import { PickerWithAdd } from "./PickerWithAdd";

type Company = { id: number; name: string };

// The Purchase/Sales/Stock Book registers are all keyed off an
// Authorised Manufacturing Company, and on a fresh install (or after
// removing the old demo Jain Irrigation/Finolex Plasson seed rows) that
// list starts empty. Before this existed, an empty list left the
// operator stuck: the dropdown showed nothing but a disabled-button
// hint to "go add one in Scheme Settings", so a dealer trying to record
// their first purchase found the whole page unusable with no visible
// way forward on the page itself. This puts a quick "add a company"
// form right next to the picker so a first bill can be entered
// immediately, without leaving the page or knowing Settings exists.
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
    <PickerWithAdd
      label={t("common.authorisedCompany")}
      addLabel={t("common.addCompany")}
      namePlaceholder={t("common.companyName")}
      emptyLabel={t("common.noCompaniesYet")}
      selectLabel={t("common.selectCompany")}
      saveLabel={t("common.save")}
      savingLabel={t("common.saving")}
      items={companies}
      value={value}
      onChange={onChange}
      createUrl="/api/manufacturing-companies"
      queryKey="companies"
    />
  );
}
