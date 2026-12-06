import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { BoqItem, ManufacturingCompany, ProductCategory } from "../../api/types";

function rupees(paise: number) {
  return (paise / 100).toFixed(2);
}

function trimZeros(n: number) {
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

type Batch = { batch_no: string; total_quantity: number; allocated_quantity: number; remaining_quantity: number };

// Batch No. is picked from real, already-recorded purchase batches -- never
// typed freely -- so a Tax Invoice line can only ever cite a lot that
// actually came into stock (app/routers/purchases.py::list_batches). A row
// without a linked product falls back to every recorded batch rather than
// a scoped list. The remaining figure is derived live from real purchase/
// BOQ data (never cached), so it can go negative if more has been
// allocated across filings than was ever purchased -- shown as a warning
// rather than clamped, since that's a real discrepancy worth noticing.
function BatchNoSelect({
  productId,
  value,
  onChange,
}: {
  productId: number | null;
  value: string | null;
  onChange: (v: string | null) => void;
}) {
  const batches = useQuery({
    queryKey: ["purchase-batches", productId],
    queryFn: () => api.get<Batch[]>(`/api/purchases/batches${productId ? `?product_id=${productId}` : ""}`),
  });
  const options = batches.data || [];
  const currentMissing = value && !options.some((b) => b.batch_no === value);
  return (
    <select value={value || ""} onChange={(e) => onChange(e.target.value || null)} style={{ width: 150 }}>
      <option value="">--</option>
      {currentMissing && <option value={value!}>{value}</option>}
      {options.map((b) => (
        <option key={b.batch_no} value={b.batch_no}>
          {b.batch_no} ({trimZeros(b.remaining_quantity)} left)
        </option>
      ))}
    </select>
  );
}

function cmlForCategory(company: ManufacturingCompany | null | undefined, componentCategory: string | null | undefined) {
  if (!company || !componentCategory) return null;
  if (componentCategory === "pvc_pipe") return company.cml_pipe;
  if (componentCategory === "lateral") return company.cml_lateral;
  if (componentCategory === "filter") return company.cml_filter;
  return null;
}

export function BoqTable({
  items,
  onChange,
  productCategories,
  manufacturingCompany,
  lateralSize,
}: {
  items: BoqItem[];
  onChange: (items: BoqItem[]) => void;
  productCategories: ProductCategory[];
  manufacturingCompany?: ManufacturingCompany | null;
  // Once the farmer's lateral diameter is fixed on the scheme file, the
  // Lateral category's product dropdown only shows that diameter's
  // variants (still several dripper-class/spacing choices within it) --
  // every other category's products are never filtered by this.
  lateralSize?: string | null;
}) {
  const { t } = useTranslation();

  function updateItem(index: number, patch: Partial<BoqItem>) {
    const next = items.map((it, i) => {
      if (i !== index) return it;
      const merged = { ...it, ...patch };
      merged.amount_paise = Math.round(merged.quantity * merged.rate_paise);
      return merged;
    });
    onChange(next);
  }

  // Picking a real catalog product links the row (closing the "BOQ rows
  // don't auto-link to a product/rate" gap) and pulls in its unit/rate --
  // and, when the shop's Manufacturing Company has a CML on file for that
  // product's BIS category, suggests it into CML No. too, without ever
  // overwriting a value the operator already typed.
  function selectProduct(index: number, productId: number | null) {
    if (!productId) {
      updateItem(index, { product_id: null });
      return;
    }
    const category = productCategories.find((c) => c.products.some((p) => p.id === productId));
    const product = category?.products.find((p) => p.id === productId);
    if (!category || !product) return;
    const row = items[index];
    const patch: Partial<BoqItem> = {
      product_id: productId,
      unit: product.unit,
      rate_paise: product.default_rate_paise,
      size_spec: product.size_spec,
    };
    if (!row.name) patch.name = category.name;
    const suggestedCml = cmlForCategory(manufacturingCompany, category.component_category);
    if (suggestedCml && !row.cml_no) patch.cml_no = suggestedCml;
    updateItem(index, patch);
  }

  function addItem(section: "fixed_cost" | "pvc_fittings") {
    onChange([
      ...items,
      {
        id: -(Date.now()),
        name: "",
        batch_no: null,
        cml_no: null,
        size_spec: null,
        quantity: 0,
        unit: "No.",
        govt_rate_paise: null,
        rate_paise: 0,
        amount_paise: 0,
        section,
        sort_order: items.length,
        product_id: null,
      },
    ]);
  }

  function removeItem(index: number) {
    onChange(items.filter((_, i) => i !== index));
  }

  const fixed = items.filter((i) => i.section === "fixed_cost");
  const fittings = items.filter((i) => i.section === "pvc_fittings");
  const fixedTotal = fixed.reduce((s, i) => s + i.amount_paise, 0);
  const fittingsTotal = fittings.reduce((s, i) => s + i.amount_paise, 0);

  function renderSection(title: string, rows: BoqItem[], section: "fixed_cost" | "pvc_fittings") {
    return (
      <div style={{ marginTop: 14 }}>
        <div className="pk-card-title">{title}</div>
        <table className="pk-table">
          <thead>
            <tr>
              <th>Item</th>
              <th>Product</th>
              <th>Batch No.</th>
              <th>CML No.</th>
              <th>Size</th>
              <th>Qty</th>
              <th>Unit</th>
              <th>Rate</th>
              <th>Amount</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const index = items.indexOf(row);
              return (
                <tr key={row.id ?? index}>
                  <td>
                    <input value={row.name} onChange={(e) => updateItem(index, { name: e.target.value })} style={{ width: "100%" }} />
                  </td>
                  <td>
                    <select
                      value={row.product_id ?? ""}
                      onChange={(e) => selectProduct(index, e.target.value ? Number(e.target.value) : null)}
                      style={{ width: 140 }}
                    >
                      <option value="">--</option>
                      {productCategories.map((cat) => {
                        const products =
                          cat.name === "Lateral" && lateralSize
                            ? cat.products.filter((p) => p.size_spec.startsWith(lateralSize))
                            : cat.products;
                        return (
                          <optgroup key={cat.id} label={cat.name}>
                            {products.map((p) => (
                              <option key={p.id} value={p.id}>
                                {p.size_spec}
                              </option>
                            ))}
                          </optgroup>
                        );
                      })}
                    </select>
                  </td>
                  <td>
                    <BatchNoSelect
                      productId={row.product_id}
                      value={row.batch_no}
                      onChange={(v) => updateItem(index, { batch_no: v })}
                    />
                  </td>
                  <td>
                    <input
                      value={row.cml_no || ""}
                      onChange={(e) => updateItem(index, { cml_no: e.target.value || null })}
                      style={{ width: 90 }}
                    />
                  </td>
                  <td>
                    <input
                      value={row.size_spec || ""}
                      onChange={(e) => updateItem(index, { size_spec: e.target.value })}
                      style={{ width: 110 }}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      value={row.quantity}
                      onChange={(e) => updateItem(index, { quantity: Number(e.target.value) })}
                      style={{ width: 80 }}
                    />
                  </td>
                  <td>{row.unit}</td>
                  <td>
                    <input
                      type="number"
                      value={row.rate_paise / 100}
                      onChange={(e) => updateItem(index, { rate_paise: Math.round(Number(e.target.value) * 100) })}
                      style={{ width: 80 }}
                    />
                  </td>
                  <td>{rupees(row.amount_paise)}</td>
                  <td>
                    <button className="pk-btn danger" type="button" onClick={() => removeItem(index)}>
                      ×
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <button className="pk-btn secondary" type="button" onClick={() => addItem(section)} style={{ marginTop: 6 }}>
          + {t("boq.addItem")}
        </button>
      </div>
    );
  }

  return (
    <div>
      <div className="pk-card-title">{t("boq.materialList")}</div>
      {renderSection(t("boq.fixedCost"), fixed, "fixed_cost")}
      {renderSection(t("boq.pvcFittings"), fittings, "pvc_fittings")}
      <div style={{ textAlign: "right", marginTop: 10, fontSize: 13 }}>
        <div>
          {t("boq.fixedCostTotal")}: <b>{rupees(fixedTotal)}</b>
        </div>
        <div>
          {t("boq.fittingsTotal")}: <b>{rupees(fittingsTotal)}</b>
        </div>
        <div style={{ color: "var(--pk-teal-dark)" }}>
          {t("boq.totalAmount")}: <b>{rupees(fixedTotal + fittingsTotal)}</b>
        </div>
      </div>
    </div>
  );
}
