import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { District, Farmer, Quotation, QuotationItem, QuotationSettings, Taluka, Village } from "../api/types";
import { enforceLateralSize, LARGE_AREA_THRESHOLD_HA } from "../lib/lateralRule";

function rupees(paise: number) {
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

// The dealer's own BOQ material table (pipe_lookup.py) only auto-fills
// quantities for the first two -- the other 13 are still real, official
// POCRA/PMKSY spacing categories (Pocra_File.pdf, section 9A) that a
// quotation can be filed under to get the correct government subsidy
// cost-ceiling (app/services/subsidy_cost_limit.py), just without
// automatic material quantities; those still need entering by hand.
const LATERAL_SPACING_OPTIONS = [
  "1.20x0.60",
  "1.50x0.60",
  "1.80x0.60",
  "2.50x0.60",
  "1.50x1.50",
  "2.00x2.00",
  "2.50x2.50",
  "3.00x3.00",
  "4.00x4.00",
  "5.00x5.00",
  "6.00x6.00",
  "8.00x8.00",
  "9.00x9.00",
  "10.00x10.00",
  "12.00x12.00",
];

export default function QuotationDetail() {
  const { t } = useTranslation();
  const params = useParams();
  const navigate = useNavigate();
  const isNew = params.id === "new";
  // A negative id is a placeholder from an offline create (see
  // lib/offlineOutbox.ts) -- the server doesn't know this quotation
  // exists yet, so the load-from-server effect below leaves it alone
  // rather than fetching one that, as far as the server knows, was
  // never created; save()'s own local state is what's shown until sync.
  const isLocalOnlyId = !isNew && !!params.id && Number(params.id) < 0;
  const [quotation, setQuotation] = useState<Quotation | null>(null);
  const [items, setItems] = useState<QuotationItem[]>([]);
  const [farmerId, setFarmerId] = useState<number | null>(null);
  const [schemeId, setSchemeId] = useState<number | null>(null);
  const [cropId, setCropId] = useState<number | null>(null);
  const [manufacturingCompanyId, setManufacturingCompanyId] = useState<number | null>(null);
  const [cgst, setCgst] = useState(2.5);
  const [sgst, setSgst] = useState(2.5);
  const [subsidy, setSubsidy] = useState(0);
  const [fileExpense, setFileExpense] = useState("0");
  const [amountDeposited, setAmountDeposited] = useState("0");

  // Quick Quotation -- a brand-new farmer typed directly on this screen
  // (never picked from the existing farmer list), with the material list
  // generated straight from Area (ha) via the same dealer reference table
  // BOQ's own "fill from Area" uses. Default mode for a new quotation;
  // "Existing Farmer" below switches back to the original pick-from-list
  // + manual-item flow for a quotation tied to a scheme file's own farmer.
  const [farmerMode, setFarmerMode] = useState<"new" | "existing">("new");
  const [newFarmerName, setNewFarmerName] = useState("");
  const [newFarmerVillage, setNewFarmerVillage] = useState("");
  const [newFarmerMobile, setNewFarmerMobile] = useState("");
  const [areaHa, setAreaHa] = useState("");
  const [lateralSpacing, setLateralSpacing] = useState("1.20x0.60");
  const [lateralSize, setLateralSize] = useState("");
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);

  // The land itself -- captured here, before any LandParcel/SchemeFile
  // exists, so "Convert to Filing" can find-or-create the real parcel
  // from these instead of asking for them again.
  const [landDistrictId, setLandDistrictId] = useState<number | null>(null);
  const [landTalukaId, setLandTalukaId] = useState<number | null>(null);
  const [landVillageId, setLandVillageId] = useState<number | null>(null);
  const [surveyGatNo, setSurveyGatNo] = useState("");
  const [landAreaHa, setLandAreaHa] = useState("");
  const [converting, setConverting] = useState(false);
  const [convertError, setConvertError] = useState<string | null>(null);

  // "Search existing farmer by mobile" -- typing a mobile already on file
  // surfaces it so the operator can pick it instead of creating a
  // duplicate farmer record for the same person.
  const [mobileMatch, setMobileMatch] = useState<Farmer | null>(null);

  const farmers = useQuery({ queryKey: ["farmers"], queryFn: () => api.get<Farmer[]>("/api/farmers") });
  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<any[]>("/api/schemes") });
  const crops = useQuery({ queryKey: ["crops"], queryFn: () => api.get<any[]>("/api/crops") });
  const companies = useQuery({ queryKey: ["manufacturing-companies"], queryFn: () => api.get<any[]>("/api/manufacturing-companies") });
  // The real catalog's own Lateral products (Class 2/3, 40/50/60cm, ...)
  // -- offering exactly what's actually in stock instead of a generic
  // 12mm/16mm choice, per the shop's own feedback that a farmer needs to
  // pick the specific one, not just the pipe diameter.
  const productCategories = useQuery({ queryKey: ["product-categories"], queryFn: () => api.get<any[]>("/api/products/categories") });
  const lateralProducts: { size_spec: string }[] =
    productCategories.data?.find((c: any) => c.name === "Lateral")?.products || [];
  const districts = useQuery({ queryKey: ["districts"], queryFn: () => api.get<District[]>("/api/locations/districts") });
  const talukas = useQuery({
    queryKey: ["talukas", landDistrictId],
    queryFn: () => api.get<Taluka[]>(`/api/locations/talukas?district_id=${landDistrictId}`),
    enabled: !!landDistrictId,
  });
  const villages = useQuery({
    queryKey: ["villages", landTalukaId],
    queryFn: () => api.get<Village[]>(`/api/locations/villages?taluka_id=${landTalukaId}`),
    enabled: !!landTalukaId,
  });
  const quotationDefaults = useQuery({
    queryKey: ["quotation-settings"],
    queryFn: () => api.get<QuotationSettings>("/api/quotation-settings"),
    enabled: isNew,
  });

  // A brand-new quotation opens pre-filled from Quotation Settings
  // (CGST/SGST/File Expense) instead of this component's own hardcoded
  // 2.5/2.5/0 -- picking a scheme afterward can still override CGST/SGST
  // with that scheme's own rates, same as before.
  useEffect(() => {
    if (isNew && quotationDefaults.data) {
      setCgst(quotationDefaults.data.default_cgst_pct);
      setSgst(quotationDefaults.data.default_sgst_pct);
      setFileExpense(String(quotationDefaults.data.default_file_expense_paise / 100));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isNew, quotationDefaults.data]);

  useEffect(() => {
    if (!isNew && !isLocalOnlyId && params.id) {
      api.get<Quotation>(`/api/quotations/${params.id}`).then((q) => {
        setQuotation(q);
        setItems(q.items);
        setFarmerId(q.farmer_id);
        setSchemeId(q.scheme_id);
        setCropId(q.crop_id);
        setManufacturingCompanyId(q.manufacturing_company_id);
        setCgst(q.cgst_pct);
        setSgst(q.sgst_pct);
        setSubsidy(q.subsidy_pct);
        setFileExpense(String(q.file_expense_paise / 100));
        setAmountDeposited(String(q.amount_deposited_paise / 100));
        setLandDistrictId(q.land_district_id);
        setLandTalukaId(q.land_taluka_id);
        setLandVillageId(q.land_village_id);
        setSurveyGatNo(q.survey_gat_no || "");
        setLandAreaHa(q.land_area_ha != null ? String(q.land_area_ha) : "");
        setLateralSize(q.lateral_size || "");
      });
    }
  }, [isNew, params.id]);

  // Debounced so every keystroke doesn't fire a search -- matches on
  // mobile only (never a name substring, which could surface an
  // unrelated farmer and invite picking the wrong one).
  useEffect(() => {
    if (!isNew || farmerMode !== "new" || newFarmerMobile.trim().length < 7) {
      setMobileMatch(null);
      return;
    }
    const handle = setTimeout(() => {
      api
        .get<Farmer[]>(`/api/farmers?search=${encodeURIComponent(newFarmerMobile.trim())}`)
        .then((results) => setMobileMatch(results.find((f) => f.mobile === newFarmerMobile.trim()) || null))
        .catch(() => setMobileMatch(null));
    }, 400);
    return () => clearTimeout(handle);
  }, [isNew, farmerMode, newFarmerMobile]);

  function useExistingFarmer(farmer: Farmer) {
    setFarmerMode("existing");
    setFarmerId(farmer.id);
    setMobileMatch(null);
  }

  async function convertToFiling() {
    if (!quotation) return;
    setConverting(true);
    setConvertError(null);
    try {
      const result = await api.post<{ scheme_file_id: number; already_converted: boolean }>(
        `/api/quotations/${quotation.id}/convert-to-filing`
      );
      navigate(`/farmer-filing/${result.scheme_file_id}`);
    } catch (e: any) {
      setConvertError(e.message || "Could not convert this quotation to a filing.");
    } finally {
      setConverting(false);
    }
  }

  async function onSchemeChange(id: number | null) {
    setSchemeId(id);
    // New quotations only -- an existing one's tax rates were already
    // chosen (or edited) once and shouldn't be silently overwritten.
    if (!quotation && id) {
      const settings = await api.get<any>(`/api/schemes/${id}/settings`).catch(() => null);
      if (settings) {
        setCgst(settings.cgst_pct);
        setSgst(settings.sgst_pct);
      }
    }
  }

  function addItem() {
    setItems([
      ...items,
      { description: "", quantity: 0, unit: "No.", rate_paise: 0, product_id: null, sort_order: items.length, cml_no: "", section: "fixed_cost" },
    ]);
  }

  function updateItem(i: number, patch: Partial<QuotationItem>) {
    setItems(items.map((it, idx) => (idx === i ? { ...it, ...patch } : it)));
  }

  async function generateFromArea() {
    setGenerateError(null);
    const area = Number(areaHa);
    if (!area || area <= 0) return;
    setGenerating(true);
    try {
      const sizeParam = lateralSize ? `&lateral_size=${encodeURIComponent(lateralSize)}` : "";
      const materials = await api.get<QuotationItem[]>(
        `/api/quotations/materials-by-area?area_ha=${area}&lateral_spacing=${lateralSpacing}${sizeParam}`
      );
      setItems(materials);
    } catch (e: any) {
      setGenerateError(e.message || "Could not generate the material list for this area.");
    } finally {
      setGenerating(false);
    }
  }

  async function save() {
    let effectiveFarmerId = farmerId;
    if (isNew && farmerMode === "new") {
      if (!newFarmerName.trim()) return;
      const farmer = await api.post<Farmer>(
        "/api/farmers",
        {
          name: newFarmerName.trim(),
          mobile: newFarmerMobile.trim() || null,
          address: newFarmerVillage.trim() || null,
        },
        { queueOffline: true, isCreate: true, label: `New farmer: ${newFarmerName.trim()}` }
      );
      effectiveFarmerId = farmer.id;
      setFarmerId(farmer.id);
    }
    if (!effectiveFarmerId) return;
    const effectiveAreaHa = isNew && farmerMode === "new" ? Number(areaHa) || null : quotation?.area_ha ?? null;
    const payload = {
      // Read (and only read) by api/client.ts's withExpectedUpdatedAt to
      // ask the server to reject this save (409) if someone else's edit
      // landed first -- QuotationIn itself has no such field, so this is
      // ignored by the request schema on an update and harmless on a
      // create (quotation is null then, so this is simply absent).
      updated_at: quotation?.updated_at,
      farmer_id: effectiveFarmerId,
      scheme_file_id: quotation?.scheme_file_id ?? null,
      scheme_id: schemeId,
      crop_id: cropId,
      manufacturing_company_id: manufacturingCompanyId,
      date: quotation?.date || new Date().toISOString().slice(0, 10),
      area_ha: effectiveAreaHa,
      spacing_label: isNew && farmerMode === "new" ? lateralSpacing : quotation?.spacing_label ?? null,
      land_district_id: landDistrictId,
      land_taluka_id: landTalukaId,
      land_village_id: landVillageId,
      survey_gat_no: surveyGatNo.trim() || null,
      land_area_ha: Number(landAreaHa) || null,
      lateral_size: enforceLateralSize(effectiveAreaHa, lateralSize || null),
      cgst_pct: cgst,
      sgst_pct: sgst,
      subsidy_pct: subsidy,
      file_expense_paise: Math.round(Number(fileExpense || 0) * 100),
      amount_deposited_paise: Math.round(Number(amountDeposited || 0) * 100),
      items,
    };
    const label = `Quotation: ${quotation?.quotation_number || newFarmerName.trim() || effectiveFarmerId}`;
    const saved = quotation
      ? await api.put<Quotation>(`/api/quotations/${quotation.id}`, payload, { queueOffline: true, label })
      : await api.post<Quotation>("/api/quotations", payload, { queueOffline: true, isCreate: true, label });
    setQuotation(saved);
    setItems(saved.items);
    if (isNew) navigate(`/quotations/${saved.id}`, { replace: true });
  }

  const subtotal = items.reduce((s, i) => s + i.quantity * i.rate_paise, 0);

  return (
    <div>
      <div className="pk-page-header">
        <h1>{quotation ? quotation.quotation_number : t("dashboard.newQuotation")}</h1>
      </div>

      <div className="pk-card">
        {isNew && (
          <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
            <button
              type="button"
              className={farmerMode === "new" ? "pk-btn" : "pk-btn secondary"}
              onClick={() => setFarmerMode("new")}
            >
              {t("quotation.newFarmerMode")}
            </button>
            <button
              type="button"
              className={farmerMode === "existing" ? "pk-btn" : "pk-btn secondary"}
              onClick={() => setFarmerMode("existing")}
            >
              {t("quotation.existingFarmerMode")}
            </button>
          </div>
        )}

        {isNew && farmerMode === "new" ? (
          <>
            <div style={{ fontSize: 12, color: "var(--pk-text-muted)", marginBottom: 10 }}>
              {t("quotation.quickQuotationHint")}
            </div>
            <div className="pk-field-grid">
              <div className="pk-field">
                <label>{t("farmer.name")}</label>
                <input value={newFarmerName} onChange={(e) => setNewFarmerName(e.target.value)} autoFocus />
              </div>
              <div className="pk-field">
                <label>{t("farmer.village")}</label>
                <input value={newFarmerVillage} onChange={(e) => setNewFarmerVillage(e.target.value)} />
              </div>
              <div className="pk-field">
                <label>{t("farmer.mobile")}</label>
                <input value={newFarmerMobile} onChange={(e) => setNewFarmerMobile(e.target.value)} />
              </div>
            </div>
            {mobileMatch && (
              <div
                className="pk-checklist-item"
                style={{ background: "var(--pk-amber-light)", color: "var(--pk-warning-text)", margin: "8px 0", display: "flex", justifyContent: "space-between", alignItems: "center" }}
              >
                <span>
                  {t("quotation.mobileAlreadyKnown", { name: mobileMatch.name, mobile: mobileMatch.mobile })}
                </span>
                <button className="pk-btn secondary" type="button" onClick={() => useExistingFarmer(mobileMatch)}>
                  {t("quotation.useThisFarmer")}
                </button>
              </div>
            )}

            <div className="pk-card-title" style={{ marginTop: 14 }}>
              {t("quotation.landSectionTitle")}
            </div>
            <div className="pk-field-grid">
              <div className="pk-field">
                <label>{t("farmer.district")}</label>
                <select
                  value={landDistrictId ?? ""}
                  onChange={(e) => {
                    setLandDistrictId(e.target.value ? Number(e.target.value) : null);
                    setLandTalukaId(null);
                    setLandVillageId(null);
                  }}
                >
                  <option value="">--</option>
                  {(districts.data || []).map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name_en}
                    </option>
                  ))}
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.taluka")}</label>
                <select
                  value={landTalukaId ?? ""}
                  disabled={!landDistrictId}
                  onChange={(e) => {
                    setLandTalukaId(e.target.value ? Number(e.target.value) : null);
                    setLandVillageId(null);
                  }}
                >
                  <option value="">--</option>
                  {(talukas.data || []).map((t2) => (
                    <option key={t2.id} value={t2.id}>
                      {t2.name_en}
                    </option>
                  ))}
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.village")}</label>
                <select
                  value={landVillageId ?? ""}
                  disabled={!landTalukaId}
                  onChange={(e) => setLandVillageId(e.target.value ? Number(e.target.value) : null)}
                >
                  <option value="">--</option>
                  {(villages.data || []).map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name_en}
                    </option>
                  ))}
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.surveyGatNo")}</label>
                <input value={surveyGatNo} onChange={(e) => setSurveyGatNo(e.target.value)} />
              </div>
              <div className="pk-field">
                <label>{t("quotation.totalLandArea")}</label>
                <input type="number" value={landAreaHa} onChange={(e) => setLandAreaHa(e.target.value)} />
              </div>
              <div className="pk-field">
                <label>{t("quotation.dripArea")}</label>
                <input
                  type="number"
                  value={areaHa}
                  onChange={(e) => {
                    const newArea = Number(e.target.value) || null;
                    setAreaHa(e.target.value);
                    // "Automatically select 16mm" per the rule, not just
                    // disable 12mm -- a blank/unset lateral size at or
                    // above the threshold gets picked for the operator,
                    // not left for them to notice 12mm is now disabled.
                    if (newArea != null && newArea >= LARGE_AREA_THRESHOLD_HA) setLateralSize("16mm");
                  }}
                />
              </div>
              <div className="pk-field">
                <label>{t("quotation.lateralSpacing")}</label>
                <select value={lateralSpacing} onChange={(e) => setLateralSpacing(e.target.value)}>
                  {LATERAL_SPACING_OPTIONS.map((s) => (
                    <option key={s} value={s}>
                      {s.replace("x", " x ")} m
                    </option>
                  ))}
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.lateralSize")}</label>
                <select
                  value={lateralSize}
                  onChange={(e) => setLateralSize(e.target.value)}
                >
                  <option value="">--</option>
                  <optgroup label="12mm">
                    {lateralProducts
                      .filter((p) => p.size_spec.startsWith("12mm"))
                      .map((p) => (
                        <option key={p.size_spec} value={p.size_spec} disabled={Number(areaHa) >= LARGE_AREA_THRESHOLD_HA}>
                          {p.size_spec}
                        </option>
                      ))}
                  </optgroup>
                  <optgroup label="16mm">
                    {lateralProducts
                      .filter((p) => p.size_spec.startsWith("16mm"))
                      .map((p) => (
                        <option key={p.size_spec} value={p.size_spec}>
                          {p.size_spec}
                        </option>
                      ))}
                  </optgroup>
                </select>
                {Number(areaHa) >= LARGE_AREA_THRESHOLD_HA && (
                  <span style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>
                    {t("quotation.largeAreaRequires16mm", { threshold: LARGE_AREA_THRESHOLD_HA })}
                  </span>
                )}
              </div>
            </div>
            {generateError && (
              <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginTop: 8 }}>
                {generateError}
              </div>
            )}
            <button
              type="button"
              className="pk-btn secondary"
              onClick={generateFromArea}
              disabled={!areaHa || Number(areaHa) <= 0 || generating}
              style={{ marginTop: 8 }}
            >
              {generating ? t("quotation.generating") : t("quotation.generateMaterials")}
            </button>
          </>
        ) : (
          <div className="pk-field-grid">
            <div className="pk-field">
              <label>{t("farmer.name")}</label>
              <select value={farmerId ?? ""} onChange={(e) => setFarmerId(Number(e.target.value))} disabled={!isNew}>
                <option value="">--</option>
                {(farmers.data || []).map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} — {f.mobile}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}

        <div className="pk-field-grid">
          <div className="pk-field">
            <label>{t("farmer.scheme")}</label>
            <select
              value={schemeId ?? ""}
              disabled={!!quotation?.scheme_file_id}
              onChange={(e) => onSchemeChange(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">--</option>
              {(schemes.data || [])
                .filter((s: any) => s.is_active)
                .map((s: any) => (
                  <option key={s.id} value={s.id}>
                    {s.name_en}
                    {!s.is_built ? " (not set up yet)" : ""}
                  </option>
                ))}
            </select>
            {quotation?.scheme_file_id && (
              <span style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>Set by the scheme file this came from</span>
            )}
          </div>
          <div className="pk-field">
            <label>{t("farmer.crop")}</label>
            <select value={cropId ?? ""} onChange={(e) => setCropId(e.target.value ? Number(e.target.value) : null)}>
              <option value="">--</option>
              {(crops.data || []).map((c: any) => (
                <option key={c.id} value={c.id}>
                  {c.name_en}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>{t("review.manufacturingCompany")}</label>
            <select
              value={manufacturingCompanyId ?? ""}
              onChange={(e) => setManufacturingCompanyId(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">--</option>
              {(companies.data || []).map((c: any) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <span style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>Prints as the AUTHORIZED DEALER badge</span>
          </div>
          <div className="pk-field">
            <label>{t("quotation.cgst")} %</label>
            <input type="number" value={cgst} onChange={(e) => setCgst(Number(e.target.value))} />
          </div>
          <div className="pk-field">
            <label>{t("quotation.sgst")} %</label>
            <input type="number" value={sgst} onChange={(e) => setSgst(Number(e.target.value))} />
          </div>
          <div className="pk-field">
            <label>{t("quotation.subsidy")} %</label>
            <input type="number" value={subsidy} onChange={(e) => setSubsidy(Number(e.target.value))} />
          </div>
          <div className="pk-field">
            <label>{t("quotation.fileExpense")}</label>
            <input type="number" value={fileExpense} onChange={(e) => setFileExpense(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>{t("quotation.amountDeposited")}</label>
            <input type="number" value={amountDeposited} onChange={(e) => setAmountDeposited(e.target.value)} />
          </div>
        </div>
      </div>

      <div className="pk-card">
        <table className="pk-table">
          <thead>
            <tr>
              <th>Material</th>
              <th>CML No.</th>
              <th>Qty</th>
              <th>Unit</th>
              <th>Rate</th>
              <th>Amount</th>
              <th>Type</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item, i) => (
              <tr key={i}>
                <td>
                  <input value={item.description} onChange={(e) => updateItem(i, { description: e.target.value })} style={{ width: "100%" }} />
                </td>
                <td>
                  <input value={item.cml_no || ""} onChange={(e) => updateItem(i, { cml_no: e.target.value })} style={{ width: 100 }} />
                </td>
                <td>
                  <input type="number" value={item.quantity} onChange={(e) => updateItem(i, { quantity: Number(e.target.value) })} style={{ width: 80 }} />
                </td>
                <td>
                  <input value={item.unit} onChange={(e) => updateItem(i, { unit: e.target.value })} style={{ width: 60 }} />
                </td>
                <td>
                  <input
                    type="number"
                    value={item.rate_paise / 100}
                    onChange={(e) => updateItem(i, { rate_paise: Math.round(Number(e.target.value) * 100) })}
                    style={{ width: 80 }}
                  />
                </td>
                <td>₹{rupees(item.quantity * item.rate_paise)}</td>
                <td>
                  <select
                    value={item.section ?? "fixed_cost"}
                    onChange={(e) => updateItem(i, { section: e.target.value as "fixed_cost" | "pvc_fittings" })}
                  >
                    <option value="fixed_cost">Main item</option>
                    <option value="pvc_fittings">Fitting</option>
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <button className="pk-btn secondary" type="button" onClick={addItem} style={{ marginTop: 8 }}>
          + Add item
        </button>
        <div style={{ textAlign: "right", marginTop: 10 }}>
          {t("quotation.subtotal")}: ₹{rupees(subtotal)}
        </div>
      </div>

      {quotation && quotation.id < 0 && (
        // Queued offline (see lib/offlineOutbox.ts) -- GST/subsidy totals
        // are computed server-side, so there's nothing real to show until
        // this syncs; the Sync Status page tracks it meanwhile.
        <div className="pk-card">
          <p style={{ color: "var(--pk-text-muted)" }}>{t("quotation.pendingSync")}</p>
        </div>
      )}
      {quotation && quotation.id > 0 && (
        <div className="pk-card">
          <table className="pk-table" style={{ maxWidth: 360, marginLeft: "auto" }}>
            <tbody>
              <tr>
                <td>{t("quotation.subtotal")}</td>
                <td>₹{rupees(quotation.subtotal_paise)}</td>
              </tr>
              <tr>
                <td>{t("quotation.cgst")}</td>
                <td>₹{rupees(quotation.cgst_paise)}</td>
              </tr>
              <tr>
                <td>{t("quotation.sgst")}</td>
                <td>₹{rupees(quotation.sgst_paise)}</td>
              </tr>
              <tr>
                <td>
                  <b>{t("quotation.grandTotal")}</b>
                </td>
                <td>
                  <b>₹{rupees(quotation.grand_total_paise)}</b>
                </td>
              </tr>
              {quotation.indicative_cost_paise != null && (
                <tr>
                  <td>{t("quotation.indicativeCost")}</td>
                  <td>₹{rupees(quotation.indicative_cost_paise)}</td>
                </tr>
              )}
              <tr>
                <td>
                  {t("quotation.subsidy")}
                  {quotation.subsidy_capped && (
                    <span className="pk-badge-soft" style={{ marginLeft: 8 }}>
                      {t("quotation.subsidyCapped")}
                    </span>
                  )}
                </td>
                <td>₹{rupees(quotation.subsidy_paise)}</td>
              </tr>
              {quotation.file_expense_paise > 0 && (
                <tr>
                  <td>{t("quotation.fileExpense")}</td>
                  <td>₹{rupees(quotation.file_expense_paise)}</td>
                </tr>
              )}
              <tr>
                <td style={{ color: "var(--pk-danger)" }}>
                  <b>{t("quotation.farmerPayable")}</b>
                </td>
                <td style={{ color: "var(--pk-danger)" }}>
                  <b>₹{rupees(quotation.farmer_payable_paise)}</b>
                </td>
              </tr>
              {quotation.amount_deposited_paise > 0 && (
                <>
                  <tr>
                    <td>{t("quotation.amountDeposited")}</td>
                    <td>₹{rupees(quotation.amount_deposited_paise)}</td>
                  </tr>
                  <tr>
                    <td>
                      <b>{t("quotation.balanceDue")}</b>
                    </td>
                    <td>
                      <b>₹{rupees(quotation.farmer_payable_paise - quotation.amount_deposited_paise)}</b>
                    </td>
                  </tr>
                </>
              )}
            </tbody>
          </table>
        </div>
      )}

      {convertError && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 8, textAlign: "right" }}>
          {convertError}
        </div>
      )}
      <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
        {quotation && quotation.id < 0 && (
          // Still queued offline -- none of these actions have a real
          // quotation to act on yet (see lib/offlineOutbox.ts).
          <span style={{ color: "var(--pk-text-muted)", fontSize: 12.5, alignSelf: "center" }}>
            {t("quotation.pendingSyncActions")}
          </span>
        )}
        {quotation && quotation.id > 0 && (
          <>
            <button className="pk-btn secondary" onClick={() => window.open(api.printUrl(`/api/quotations/${quotation.id}/print`), "_blank")}>
              {t("common.preview")} / {t("common.print")}
            </button>
            {!quotation.scheme_file_id && (
              <button className="pk-btn secondary" type="button" onClick={convertToFiling} disabled={converting || !quotation.scheme_id}>
                {converting ? t("quotation.converting") : t("quotation.convertToFiling")}
              </button>
            )}
            {quotation.scheme_file_id && (
              <button
                className="pk-btn secondary"
                type="button"
                onClick={() => navigate(`/farmer-filing/${quotation.scheme_file_id}`)}
              >
                {t("quotation.openFiling")}
              </button>
            )}
            <button
              className="pk-btn secondary"
              onClick={async () => {
                if (quotation.scheme_file_id) {
                  const sf = await api.get<any>(`/api/scheme-files/${quotation.scheme_file_id}`);
                  if (!sf.presanction_date) {
                    const proceed = window.confirm(
                      "No pre-sanction recorded for this scheme file yet. The tax invoice is normally issued only " +
                        "after pre-sanction is approved. Convert to invoice anyway?"
                    );
                    if (!proceed) return;
                  }
                }
                const r = await api.post<{ invoice_id: number }>(`/api/quotations/${quotation.id}/convert-to-invoice`);
                // Open the full papers bundle right away -- within this same click
                // so the browser doesn't treat it as an unrequested popup.
                if (quotation.scheme_file_id) {
                  window.open(api.printUrl(`/api/scheme-files/${quotation.scheme_file_id}/papers/all`), "_blank");
                }
                navigate(`/invoices/${r.invoice_id}`);
              }}
            >
              Convert to Invoice
            </button>
          </>
        )}
        <button className="pk-btn" onClick={save}>
          {t("common.save")}
        </button>
      </div>
    </div>
  );
}
