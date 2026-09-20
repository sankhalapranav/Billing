import { useTranslation } from "react-i18next";
import { PickerWithAdd } from "./PickerWithAdd";

type Supplier = { id: number; name: string };

// AddBillForm (Purchase.tsx) and ImportCsvForm both require a supplier
// to be picked before a bill can be saved -- `save()` silently no-ops
// (`if (!supplierId || !billNo) return;`) when none is selected. On a
// fresh install the supplier list is empty (nothing seeds it, same as
// the manufacturing-company list before CompanyPicker existed), so the
// dropdown had nothing to pick and clicking "Save Bill" did nothing
// with no error shown -- indistinguishable from the bill simply not
// saving. This is the same fix as CompanyPicker, generalized via
// PickerWithAdd, for the second empty-list trap in the same form.
export function SupplierPicker({
  suppliers,
  value,
  onChange,
}: {
  suppliers: Supplier[];
  value: number | "";
  onChange: (id: number | "") => void;
}) {
  const { t } = useTranslation();
  return (
    <PickerWithAdd
      label={t("common.supplier")}
      addLabel={t("common.addSupplier")}
      namePlaceholder={t("common.supplierName")}
      emptyLabel={t("common.noSuppliersYet")}
      selectLabel={t("common.selectSupplier")}
      saveLabel={t("common.save")}
      savingLabel={t("common.saving")}
      items={suppliers}
      value={value}
      onChange={onChange}
      createUrl="/api/suppliers"
      queryKey="suppliers"
    />
  );
}
