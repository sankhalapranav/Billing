import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, ApiError, type OfflineQueueOptions } from "../api/client";
import type {
  BoqItem,
  Corner,
  District,
  Farmer,
  GovtRecordLink,
  LandParcel,
  ManufacturingCompany,
  Product,
  ProductCategory,
  Quotation,
  SchemeFile,
  Taluka,
  Village,
} from "../api/types";
import { FieldMap } from "../features/map/FieldMap";
import { DesignPanel } from "../features/design/DesignPanel";
import { BoqTable } from "../features/design/BoqTable";
import { AddLocationInline } from "../features/farmer-filing/AddLocationInline";
import { DocumentsPanel } from "../features/farmer-filing/DocumentsPanel";
import { RequiredDocumentChecklist } from "../features/farmer-filing/RequiredDocumentChecklist";
import { PapersPanel } from "../features/farmer-filing/PapersPanel";
import { PresanctionPanel } from "../features/farmer-filing/PresanctionPanel";
import { ApplicationStatusPanel } from "../features/farmer-filing/ApplicationStatusPanel";
import { FilingStatusSummaryPanel } from "../features/farmer-filing/FilingStatusSummaryPanel";
import { DeliveryChallanPanel } from "../features/farmer-filing/DeliveryChallanPanel";
import { JointHoldersPanel } from "../features/farmer-filing/JointHoldersPanel";

const STEPS = ["workflow.farmerField", "workflow.materialLayout", "workflow.reviewPapers"];

// The dealer's area-based pipe/lateral/valve lookup table only covers two
// lateral spacing categories (see backend/app/services/pipe_lookup.py).
// Anything else falls back to "custom" and the automatic area lookup is
// skipped -- the design-engine/map path still works for those.
function lateralSpacingKey(row?: number | null, plant?: number | null): string | null {
  if (row === 1.5 && plant === 0.6) return "1.50x0.60";
  if (row === 1.2 && plant === 0.6) return "1.20x0.60";
  return null;
}

// The 7/12 recorded area and the map-derived area (from the marked
// corners) should be in the same ballpark for the same field. A wild
// mismatch almost always means a corner was clicked on a zoomed-out map,
// or two corners are swapped/duplicated -- never silently trust either
// number in that case; tell the operator to recheck the pins.
function areaMismatchWarning(area712?: number | null, areaMap?: number | null): string | null {
  if (!area712 || !areaMap || area712 <= 0 || areaMap <= 0) return null;
  const ratio = areaMap / area712;
  if (ratio > 3 || ratio < 1 / 3) {
    return `The map area (${areaMap} ha) doesn't match the 7/12 area (${area712} ha) — one or more corners look misplaced. Clear points and re-mark them, ideally after zooming in close on the plot.`;
  }
  return null;
}

function useLocations(districtId: number | null, talukaId: number | null) {
  const districts = useQuery({ queryKey: ["districts"], queryFn: () => api.get<District[]>("/api/locations/districts") });
  const talukas = useQuery({
    queryKey: ["talukas", districtId],
    queryFn: () => api.get<Taluka[]>(`/api/locations/talukas?district_id=${districtId}`),
    enabled: !!districtId,
  });
  const villages = useQuery({
    queryKey: ["villages", talukaId],
    queryFn: () => api.get<Village[]>(`/api/locations/villages?taluka_id=${talukaId}`),
    enabled: !!talukaId,
  });
  return { districts, talukas, villages };
}

export default function FarmerFilingWizard() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const params = useParams();
  const isNew = params.id === "new" || !params.id;
  // A negative id is a placeholder from an offline create (see
  // lib/offlineOutbox.ts) -- it doesn't exist on the server yet, so the
  // load-from-server effect below must leave it alone rather than
  // fetching a scheme file that, as far as the server knows, was never
  // created. The state saveStep1() already set locally is what's shown
  // until this syncs and the real id takes over.
  const isLocalOnlyId = !!params.id && Number(params.id) < 0;

  const [step, setStep] = useState(1);
  const [farmer, setFarmer] = useState<Partial<Farmer>>({ name: "", mobile: "", category: "General" });
  const [parcel, setParcel] = useState<Partial<LandParcel> & { corners: Corner[] }>({ corners: [] });
  const [surveyLookupBusy, setSurveyLookupBusy] = useState(false);
  const [surveyLookupError, setSurveyLookupError] = useState<string | null>(null);
  // Tracks where the corners currently in `parcel.corners` actually came
  // from, so the save below can send honest boundary_source/
  // verification_status instead of leaving every parcel looking the same
  // regardless of how its boundary was captured.
  const [cornersSource, setCornersSource] = useState<"manual_satellite" | "legiscore_lookup">("manual_satellite");
  // Set when PUT .../corners 409s with area_mismatch_confirmation_required
  // (backend/app/routers/land_parcels.py::set_corners) -- holds the real
  // numbers from that response so the banner below can show them and offer
  // an explicit "confirm and save anyway" retry, instead of silently
  // accepting or discarding the mismatched boundary.
  const [areaMismatch, setAreaMismatch] = useState<{
    message: string;
    area_map_ha: number;
    area_712_ha: number;
    diff_ha: number;
    diff_pct: number;
  } | null>(null);
  const [cornersSaving, setCornersSaving] = useState(false);
  // Bumped whenever FieldMap's own partial-area selections change (saved,
  // edited or deleted) -- passed to DesignPanel below so its installation-
  // area picker refetches instead of going stale (landParcelId alone never
  // changes just because a selection did).
  const [selectionsVersion, setSelectionsVersion] = useState(0);
  const [schemeFile, setSchemeFile] = useState<Partial<SchemeFile>>({ irrigation_set_type: "Drip irrigation (inline)" });
  const [lastSaved, setLastSaved] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showLandDetails, setShowLandDetails] = useState(false);
  const [designId, setDesignId] = useState<number | null>(null);
  const [boqItems, setBoqItems] = useState<BoqItem[]>([]);
  const [checklist, setChecklist] = useState<string[]>([]);
  const [autoBoqNote, setAutoBoqNote] = useState<string | null>(null);
  const [linkedQuotation, setLinkedQuotation] = useState<Quotation | null>(null);
  const [creatingQuotation, setCreatingQuotation] = useState(false);
  const [villageCenter, setVillageCenter] = useState<{ lat: number; lon: number } | null>(null);
  const lastAutoBoqKey = useRef<string | null>(null);
  const lastGeocodedVillageId = useRef<number | null>(null);

  const { districts, talukas, villages } = useLocations(farmer.district_id ?? null, farmer.taluka_id ?? null);

  // Auto-locate the map on the farmer's own selected village -- once per
  // village, and only while no corner has been pinned yet -- the same
  // Nominatim (OpenStreetMap) lookup the map's own place-name search box
  // already uses, just fired automatically instead of typed by hand.
  useEffect(() => {
    if (!farmer.village_id || parcel.corners.length > 0) return;
    if (lastGeocodedVillageId.current === farmer.village_id) return;
    const village = (villages.data || []).find((v) => v.id === farmer.village_id);
    const taluka = (talukas.data || []).find((t) => t.id === farmer.taluka_id);
    const district = (districts.data || []).find((d) => d.id === farmer.district_id);
    if (!village || !taluka || !district) return;

    lastGeocodedVillageId.current = farmer.village_id;
    let cancelled = false;
    (async () => {
      try {
        const q = `${village.name_en}, ${taluka.name_en}, ${district.name_en}, Maharashtra, India`;
        const res = await fetch(`https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(q)}`);
        const results = await res.json();
        if (!cancelled && results[0]) {
          setVillageCenter({ lat: parseFloat(results[0].lat), lon: parseFloat(results[0].lon) });
        }
      } catch {
        /* offline / blocked -- the operator can still search/pin manually */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [farmer.village_id, farmer.taluka_id, farmer.district_id, parcel.corners.length, villages.data, talukas.data, districts.data]);
  const crops = useQuery({ queryKey: ["crops"], queryFn: () => api.get<any[]>("/api/crops") });
  const companies = useQuery({
    queryKey: ["companies"],
    queryFn: () => api.get<ManufacturingCompany[]>("/api/manufacturing-companies"),
  });
  const productCategories = useQuery({
    queryKey: ["product-categories"],
    queryFn: () => api.get<ProductCategory[]>("/api/products/categories"),
  });
  // The real catalog's own Lateral products (Class 2/3, 40/50/60cm, ...)
  // -- offering exactly what's actually in stock instead of a generic
  // 12mm/16mm choice.
  const lateralProducts: Product[] = productCategories.data?.find((c) => c.name === "Lateral")?.products || [];
  const govtLinks = useQuery({ queryKey: ["govt-links"], queryFn: () => api.get<GovtRecordLink[]>("/api/govt-record-links") });
  const schemes = useQuery({ queryKey: ["schemes"], queryFn: () => api.get<any[]>("/api/schemes") });

  useEffect(() => {
    if (!isNew && !isLocalOnlyId && params.id) {
      (async () => {
        const sf = await api.get<SchemeFile>(`/api/scheme-files/${params.id}`);
        setSchemeFile(sf);
        api
          .get<{ id: number }>(`/api/scheme-files/${sf.id}/design`)
          .then((d) => setDesignId(d.id))
          .catch(() => setDesignId(null));
        const f = await api.get<Farmer>(`/api/farmers/${sf.farmer_id}`);
        setFarmer(f);
        if (sf.land_parcel_id) {
          const p = await api.get<LandParcel>(`/api/land-parcels/${sf.land_parcel_id}`);
          setParcel(p);
        }
        const items = await api.get<BoqItem[]>(`/api/scheme-files/${sf.id}/boq`);
        setBoqItems(items);
        setLastSaved(sf.last_saved_at);
      })();
    }
  }, [isNew, params.id]);

  // Shared by the step-1 corners-came-with-a-reused-parcel path and step 2's
  // own "Save" button under the map -- both PUT the same /corners endpoint,
  // so both need the same area-mismatch confirmation handling. Returns the
  // updated parcel, or null when the save was blocked pending confirmation
  // (areaMismatch is set in that case; the caller must not treat null as
  // success).
  async function saveCorners(
    parcelId: number,
    confirmAreaMismatch: boolean,
    opts?: OfflineQueueOptions
  ): Promise<LandParcel | null> {
    try {
      const p = await api.put<LandParcel>(
        `/api/land-parcels/${parcelId}/corners`,
        {
          corners: parcel.corners,
          boundary_source: cornersSource,
          boundary_verification_status: cornersSource === "legiscore_lookup" ? "unverified_lookup" : "unverified_import",
          boundary_provider_name: cornersSource === "legiscore_lookup" ? "legiscore" : null,
          confirm_area_mismatch: confirmAreaMismatch,
        },
        opts
      );
      setAreaMismatch(null);
      return p;
    } catch (e) {
      if (e instanceof ApiError && e.status === 409 && (e.detail as any)?.code === "area_mismatch_confirmation_required") {
        setAreaMismatch(e.detail as any);
        return null;
      }
      throw e;
    }
  }

  async function saveStep1(confirmAreaMismatch = false) {
    setSaving(true);
    setError(null);
    try {
      let f: Farmer;
      if (farmer.id) {
        f = await api.put<Farmer>(`/api/farmers/${farmer.id}`, farmer, {
          queueOffline: true,
          label: `Update farmer: ${farmer.name || farmer.id}`,
        });
      } else {
        f = await api.post<Farmer>("/api/farmers", farmer, {
          queueOffline: true,
          isCreate: true,
          label: `New farmer: ${farmer.name || "(unnamed)"}`,
        });
      }
      setFarmer(f);

      let p: LandParcel = parcel as LandParcel;
      if (parcel.district_id || parcel.survey_gat_no || parcel.area_712_ha) {
        const payload = { ...parcel, farmer_id: f.id };
        p = parcel.id
          ? await api.put<LandParcel>(`/api/land-parcels/${parcel.id}`, payload, {
              queueOffline: true,
              label: `Update land parcel: ${parcel.survey_gat_no || parcel.id}`,
            })
          : await api.post<LandParcel>("/api/land-parcels", payload, {
              queueOffline: true,
              isCreate: true,
              label: `New land parcel: ${parcel.survey_gat_no || "(no Gat no.)"}`,
            });
        if (parcel.corners?.length) {
          const withCorners = await saveCorners(p.id, confirmAreaMismatch, {
            queueOffline: true,
            label: `Land parcel corners: ${parcel.survey_gat_no || p.id}`,
          });
          if (!withCorners) {
            // Blocked pending an explicit area-mismatch confirmation --
            // areaMismatch is now set (see saveCorners), so the banner
            // below can offer "confirm and save anyway". The farmer and
            // non-boundary parcel fields above DID save; only the
            // scheme-file save (and advancing to step 2) is held back,
            // so nothing is lost either way.
            setParcel(p);
            setSaving(false);
            return;
          }
          p = withCorners;
        }
        setParcel(p);
      }

      const pocra = schemes.data?.find((s: any) => s.is_built) || schemes.data?.[0];
      const sfPayload = {
        ...schemeFile,
        farmer_id: f.id,
        land_parcel_id: p.id ?? null,
        scheme_id: schemeFile.scheme_id ?? pocra?.id,
      };
      const sf = schemeFile.id
        ? await api.put<SchemeFile>(`/api/scheme-files/${schemeFile.id}`, sfPayload, {
            queueOffline: true,
            label: `Update scheme file: ${farmer.name || schemeFile.id}`,
          })
        : await api.post<SchemeFile>("/api/scheme-files", sfPayload, {
            queueOffline: true,
            isCreate: true,
            label: `New scheme file: ${farmer.name || "(unnamed farmer)"}`,
          });
      setSchemeFile(sf);
      setLastSaved(sf.last_saved_at);
      if (isNew) navigate(`/farmer-filing/${sf.id}`, { replace: true });
      setStep(2);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  async function saveStep3(exit: boolean) {
    if (!schemeFile.id) return;
    setSaving(true);
    try {
      const sf = await api.put<SchemeFile>(`/api/scheme-files/${schemeFile.id}`, schemeFile, {
        queueOffline: true,
        label: `Update scheme file: ${farmer.name || schemeFile.id}`,
      });
      setSchemeFile(sf);
      setLastSaved(sf.last_saved_at);
      if (exit) {
        navigate("/farmer-filing");
        return;
      }
      // Nothing to re-check against yet if this save is still queued
      // offline (a negative id, or this same save just got optimistically
      // queued) -- skip rather than fail a GET the outbox can't help with.
      if (sf.id > 0) {
        const cl = await api.get<{ items: string[] }>(`/api/scheme-files/${sf.id}/checklist`);
        setChecklist(cl.items);
      }
    } finally {
      setSaving(false);
    }
  }

  useEffect(() => {
    // schemeFile.id < 0 means Step 1's own save is still queued offline
    // (see lib/offlineOutbox.ts) -- there's nothing to fetch from the
    // server yet for a file it doesn't know exists, so this waits for a
    // real id rather than failing against a placeholder one.
    if (step === 3 && schemeFile.id && schemeFile.id > 0) {
      api.get<{ items: string[] }>(`/api/scheme-files/${schemeFile.id}/checklist`).then((r) => setChecklist(r.items));
    }
  }, [step, schemeFile.id]);

  // A file's quotation is generated once and then just re-opened -- re-fetch
  // whenever Step 3 is (re)entered so this doesn't create a duplicate quote
  // on a second visit, and so the real subsidy-deducted amount (not a client
  // guess) is what's shown before Tax Invoice becomes reachable.
  useEffect(() => {
    if (step === 3 && schemeFile.id && schemeFile.id > 0) {
      api
        .get<Quotation[]>(`/api/quotations?scheme_file_id=${schemeFile.id}`)
        .then((list) => setLinkedQuotation(list[0] || null));
    }
  }, [step, schemeFile.id]);

  // "Not getting triggered automatically" fix: as soon as this file has an
  // Area (ha) and a recognized lateral spacing, pull the dealer's own
  // Area -> material lookup table (backend/app/services/pipe_lookup.py)
  // and fill the pipe/lateral/valve rows -- no map corners or "Generate
  // Design" click required. Re-fires whenever area or spacing changes,
  // like a spreadsheet recalculating. PVC Fittings rows are left alone.
  useEffect(() => {
    const spacingKey = lateralSpacingKey(schemeFile.row_spacing_m, schemeFile.plant_spacing_m);
    const area = schemeFile.irrigation_area_ha;
    // schemeFile.id < 0 means Step 1's save is still queued offline -- this
    // server-side area/spacing lookup can't run against a file the server
    // doesn't know exists yet, so it waits for the real id after sync; the
    // material list stays manually editable in the meantime.
    if (step !== 2 || !schemeFile.id || schemeFile.id < 0 || !area || !spacingKey) return;

    const key = `${schemeFile.id}:${area}:${spacingKey}:${schemeFile.lateral_size || ""}`;
    if (lastAutoBoqKey.current === key) return;
    lastAutoBoqKey.current = key;

    const lateralSizeParam = schemeFile.lateral_size ? `&lateral_size=${encodeURIComponent(schemeFile.lateral_size)}` : "";
    api
      .post<BoqItem[]>(
        `/api/scheme-files/${schemeFile.id}/boq/from-area-lookup?lateral_spacing=${spacingKey}${lateralSizeParam}`
      )
      .then((items) => {
        setBoqItems(items);
        setAutoBoqNote(`Auto-filled from the ${spacingKey.replace("x", " x ")} m area table for ${area} ha.`);
      })
      .catch(() => {
        /* e.g. area outside the table's 0.20-5.00 ha range -- leave BOQ as-is */
      });
  }, [
    step,
    schemeFile.id,
    schemeFile.irrigation_area_ha,
    schemeFile.row_spacing_m,
    schemeFile.plant_spacing_m,
    schemeFile.lateral_size,
  ]);

  async function saveBoq(items: BoqItem[]) {
    setBoqItems(items);
    if (!schemeFile.id) return;
    await api.put(`/api/scheme-files/${schemeFile.id}/boq`, items.map((i) => ({ ...i })), {
      queueOffline: true,
      label: `Material list: ${farmer.name || schemeFile.id}`,
    });
  }

  async function createQuotationFromBoq() {
    if (!schemeFile.id || !farmer.id) return;
    setCreatingQuotation(true);
    try {
      const items = boqItems.map((i, idx) => ({
        product_id: i.product_id,
        description: i.name + (i.size_spec ? ` — ${i.size_spec}` : ""),
        quantity: i.quantity,
        unit: i.unit,
        rate_paise: i.rate_paise,
        sort_order: idx,
      }));
      const quote = await api.post<Quotation>(
        "/api/quotations",
        {
          farmer_id: farmer.id,
          scheme_file_id: schemeFile.id,
          scheme_id: schemeFile.scheme_id,
          date: new Date().toISOString().slice(0, 10),
          crop_id: schemeFile.crop_id,
          cgst_pct: 2.5,
          sgst_pct: 2.5,
          subsidy_pct: 80,
          items,
        },
        { queueOffline: true, isCreate: true, label: `New quotation: ${farmer.name || "(unnamed farmer)"}` }
      );
      // Stay on this step and show the real, server-computed amount rather
      // than navigating away -- the shop wants to see subtotal -> grand
      // total -> subsidy-deducted farmer payable here, before Tax Invoice.
      setLinkedQuotation(quote);
    } finally {
      setCreatingQuotation(false);
    }
  }

  function rupees(paise: number) {
    return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  const boqPreviewSubtotal = boqItems.reduce((s, i) => s + i.quantity * i.rate_paise, 0);

  return (
    <div>
      <div className="pk-page-header" style={{ marginBottom: 2 }}>
        <h1 style={{ fontSize: 20 }}>
          {farmer.name || t("dashboard.newFarmer")}{" "}
          {schemeFile.file_number && (
            <span style={{ color: "var(--pk-text-muted)", fontWeight: 400, fontSize: 15 }}>{schemeFile.file_number}</span>
          )}
        </h1>
        <div style={{ fontSize: 11, color: "var(--pk-text-muted)" }}>
          {lastSaved ? `${t("common.lastSaved")}: ${new Date(lastSaved).toLocaleTimeString()}` : t("common.notSavedYet")}
        </div>
      </div>
      <div className="pk-page-summary" style={{ marginBottom: 10 }}>
        {parcel.village_id ? `Village · ${t("farmer.surveyGatNo")} ${parcel.survey_gat_no || "-"}` : ""}
      </div>

      <div className="pk-workflow-bar">
        {STEPS.map((key, i) => {
          const stepNo = i + 1;
          const cls = "pk-workflow-step" + (step === stepNo ? " active" : "") + (stepNo < step ? " done" : "");
          return (
            <div key={key} className={cls} onClick={() => schemeFile.id && setStep(stepNo)}>
              <span className="n">{stepNo < step ? "✓" : stepNo}</span>
              {t(key)}
            </div>
          );
        })}
      </div>

      {error && <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)" }}>{error}</div>}

      {step === 1 && (
        <div>
          <div className="pk-card">
            <div className="pk-card-title">{t("farmer.beneficiary")}</div>
            <div className="pk-field-grid">
              <div className="pk-field">
                <label>{t("farmer.name")}</label>
                <input value={farmer.name || ""} onChange={(e) => setFarmer({ ...farmer, name: e.target.value })} />
              </div>
              <div className="pk-field">
                <label>{t("farmer.mobile")}</label>
                <input value={farmer.mobile || ""} onChange={(e) => setFarmer({ ...farmer, mobile: e.target.value })} />
              </div>
              <div className="pk-field">
                <label>{t("farmer.altMobile")}</label>
                <input value={farmer.alt_mobile || ""} onChange={(e) => setFarmer({ ...farmer, alt_mobile: e.target.value })} />
              </div>
              <div className="pk-field">
                <label>{t("farmer.category")}</label>
                <select value={farmer.category || "General"} onChange={(e) => setFarmer({ ...farmer, category: e.target.value })}>
                  <option>General</option>
                  <option>SC</option>
                  <option>ST</option>
                  <option>OBC</option>
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.aadhaar")}</label>
                <input
                  value={farmer.aadhaar_number || ""}
                  maxLength={12}
                  onChange={(e) => setFarmer({ ...farmer, aadhaar_number: e.target.value })}
                />
              </div>
              <div className="pk-field">
                <label>{t("farmer.farmerId")}</label>
                <input
                  value={farmer.farmer_identity_number || ""}
                  maxLength={11}
                  onChange={(e) => setFarmer({ ...farmer, farmer_identity_number: e.target.value })}
                />
              </div>
              <div className="pk-field">
                <label>{t("farmer.address")}</label>
                <input value={farmer.address || ""} onChange={(e) => setFarmer({ ...farmer, address: e.target.value })} />
              </div>
            </div>
          </div>

          <div className="pk-card">
            <div className="pk-card-title">{t("farmer.jointHolding")}</div>
            <label style={{ fontSize: 13 }}>
              <input
                type="checkbox"
                checked={!!parcel.joint_holding}
                onChange={(e) => setParcel({ ...parcel, joint_holding: e.target.checked })}
              />{" "}
              {t("farmer.jointHoldingToggle")}
            </label>
            <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 4 }}>{t("farmer.jointHoldingHint")}</div>
            {parcel.joint_holding && (
              <div style={{ marginTop: 14 }}>
                {schemeFile.id ? (
                  <JointHoldersPanel schemeFileId={schemeFile.id} />
                ) : (
                  <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)" }}>
                    Save this filing first, then come back here to add the other account holders.
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="pk-card">
            <div className="pk-card-title">{t("farmer.fieldCrop")}</div>
            <div className="pk-field-grid">
              <div className="pk-field">
                <label>{t("farmer.scheme")}</label>
                <select
                  value={schemeFile.scheme_id ?? ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, scheme_id: e.target.value ? Number(e.target.value) : undefined })}
                >
                  <option value="">--</option>
                  {(schemes.data || [])
                    .filter((s: any) => s.is_active)
                    .map((s: any) => (
                      <option key={s.id} value={s.id} disabled={!s.is_built}>
                        {s.name_en}
                        {!s.is_built ? " (reference only -- not available for filing)" : ""}
                      </option>
                    ))}
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.area")}</label>
                <input
                  type="number"
                  value={schemeFile.irrigation_area_ha ?? ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, irrigation_area_ha: Number(e.target.value) })}
                />
              </div>
              <div className="pk-field">
                <label>{t("farmer.crop")}</label>
                <select
                  value={schemeFile.crop_id ?? ""}
                  onChange={(e) => {
                    const crop = crops.data?.find((c) => c.id === Number(e.target.value));
                    setSchemeFile({
                      ...schemeFile,
                      crop_id: Number(e.target.value),
                      row_spacing_m: crop?.default_row_spacing_m ?? schemeFile.row_spacing_m,
                      plant_spacing_m: crop?.default_plant_spacing_m ?? schemeFile.plant_spacing_m,
                    });
                  }}
                >
                  <option value="">--</option>
                  {(crops.data || []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name_en}
                    </option>
                  ))}
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.spacing")}</label>
                <select
                  value={lateralSpacingKey(schemeFile.row_spacing_m, schemeFile.plant_spacing_m) ?? "custom"}
                  onChange={(e) => {
                    if (e.target.value === "custom") return;
                    const [row, plant] = e.target.value.split("x").map(Number);
                    setSchemeFile({ ...schemeFile, row_spacing_m: row, plant_spacing_m: plant });
                  }}
                >
                  <option value="1.50x0.60">1.50 x 0.60 m</option>
                  <option value="1.20x0.60">1.20 x 0.60 m</option>
                  <option value="custom">Custom</option>
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.rowSpacing")}</label>
                <input
                  type="number"
                  value={schemeFile.row_spacing_m ?? ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, row_spacing_m: Number(e.target.value) })}
                />
              </div>
              <div className="pk-field">
                <label>{t("farmer.plantSpacing")}</label>
                <input
                  type="number"
                  value={schemeFile.plant_spacing_m ?? ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, plant_spacing_m: Number(e.target.value) })}
                />
              </div>
              <div className="pk-field">
                <label>{t("farmer.lateralSize")}</label>
                <select
                  value={schemeFile.lateral_size || ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, lateral_size: e.target.value || null })}
                >
                  <option value="">--</option>
                  <optgroup label="12mm">
                    {lateralProducts
                      .filter((p) => p.size_spec.startsWith("12mm"))
                      .map((p) => (
                        <option key={p.size_spec} value={p.size_spec}>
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
              </div>
            </div>
          </div>

          <div className="pk-card">
            <div className="pk-card-title">{t("farmer.irrigationSet")}</div>
            <div className="pk-field-grid">
              <div className="pk-field">
                <label>{t("farmer.setType")}</label>
                <select
                  value={schemeFile.irrigation_set_type || ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, irrigation_set_type: e.target.value })}
                >
                  <option>Drip irrigation (inline)</option>
                  <option>Drip irrigation (online)</option>
                  <option>Sprinkler</option>
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.irrigationSource")}</label>
                <select
                  value={schemeFile.irrigation_source || ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, irrigation_source: e.target.value })}
                >
                  <option value="">--</option>
                  <option>Well</option>
                  <option>Borewell</option>
                  <option>Farm pond</option>
                  <option>Canal</option>
                  <option>Tank</option>
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.powerSource")}</label>
                <select
                  value={schemeFile.power_source || ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, power_source: e.target.value })}
                >
                  <option value="">--</option>
                  <option>Electric motor</option>
                  <option>Diesel engine</option>
                  <option>Solar pump</option>
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.soilType")}</label>
                <select value={schemeFile.soil_type || ""} onChange={(e) => setSchemeFile({ ...schemeFile, soil_type: e.target.value })}>
                  <option value="">--</option>
                  <option>Light</option>
                  <option>Medium</option>
                  <option>Heavy</option>
                </select>
              </div>
              <div className="pk-field">
                <label>{t("farmer.pumpCapacity")}</label>
                <input
                  type="number"
                  value={schemeFile.pump_capacity_hp ?? ""}
                  onChange={(e) => setSchemeFile({ ...schemeFile, pump_capacity_hp: Number(e.target.value) })}
                />
              </div>
            </div>
          </div>

          <div className="pk-card">
            <div
              className="pk-card-title"
              style={{ display: "flex", justifyContent: "space-between", cursor: "pointer" }}
              onClick={() => setShowLandDetails(!showLandDetails)}
            >
              <span>{t("farmer.landDetails")}</span>
              <span style={{ fontWeight: 400, color: "var(--pk-text-muted)", fontSize: 11 }}>{t("farmer.landDetailsHint")}</span>
            </div>
            {showLandDetails && (
              <>
                <div className="pk-field-grid">
                  <div className="pk-field">
                    <label>{t("farmer.district")}</label>
                    <select
                      value={farmer.district_id ?? ""}
                      onChange={(e) => setFarmer({ ...farmer, district_id: Number(e.target.value), taluka_id: null, village_id: null })}
                    >
                      <option value="">--</option>
                      {(districts.data || []).map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.name_en}
                        </option>
                      ))}
                    </select>
                    <AddLocationInline
                      label={t("farmer.addNewDistrict")}
                      onAdd={async (nameEn, nameMr) => {
                        const d = await api.post<District>("/api/locations/districts", { name_en: nameEn, name_mr: nameMr });
                        await districts.refetch();
                        setFarmer((prev) => ({ ...prev, district_id: d.id, taluka_id: null, village_id: null }));
                      }}
                    />
                  </div>
                  <div className="pk-field">
                    <label>{t("farmer.taluka")}</label>
                    <select
                      value={farmer.taluka_id ?? ""}
                      onChange={(e) => setFarmer({ ...farmer, taluka_id: Number(e.target.value), village_id: null })}
                    >
                      <option value="">--</option>
                      {(talukas.data || []).map((tk) => (
                        <option key={tk.id} value={tk.id}>
                          {tk.name_en}
                        </option>
                      ))}
                    </select>
                    <AddLocationInline
                      key={farmer.district_id ?? "none"}
                      label={t("farmer.addNewTaluka")}
                      disabled={!farmer.district_id}
                      emptyHint={
                        farmer.district_id && !talukas.isFetching && (talukas.data || []).length === 0
                          ? t("farmer.noTalukasYet")
                          : undefined
                      }
                      onAdd={async (nameEn, nameMr) => {
                        if (!farmer.district_id) return;
                        const tk = await api.post<Taluka>("/api/locations/talukas", {
                          district_id: farmer.district_id,
                          name_en: nameEn,
                          name_mr: nameMr,
                        });
                        await talukas.refetch();
                        setFarmer((prev) => ({ ...prev, taluka_id: tk.id, village_id: null }));
                      }}
                    />
                  </div>
                  <div className="pk-field">
                    <label>{t("farmer.village")}</label>
                    <select value={farmer.village_id ?? ""} onChange={(e) => setFarmer({ ...farmer, village_id: Number(e.target.value) })}>
                      <option value="">--</option>
                      {(villages.data || []).map((v) => (
                        <option key={v.id} value={v.id}>
                          {v.name_en}
                        </option>
                      ))}
                    </select>
                    <AddLocationInline
                      key={farmer.taluka_id ?? "none"}
                      label={t("farmer.addNewVillage")}
                      disabled={!farmer.taluka_id}
                      emptyHint={
                        farmer.taluka_id && !villages.isFetching && (villages.data || []).length === 0
                          ? t("farmer.noVillagesYet")
                          : undefined
                      }
                      onAdd={async (nameEn, nameMr) => {
                        if (!farmer.taluka_id) return;
                        const v = await api.post<Village>("/api/locations/villages", {
                          taluka_id: farmer.taluka_id,
                          name_en: nameEn,
                          name_mr: nameMr,
                        });
                        await villages.refetch();
                        setFarmer((prev) => ({ ...prev, village_id: v.id }));
                      }}
                    />
                  </div>
                  <div className="pk-field">
                    <label>{t("farmer.surveyGatNo")}</label>
                    <input
                      value={parcel.survey_gat_no || ""}
                      onChange={(e) =>
                        setParcel({
                          ...parcel,
                          survey_gat_no: e.target.value,
                          district_id: farmer.district_id ?? null,
                          taluka_id: farmer.taluka_id ?? null,
                          village_id: farmer.village_id ?? null,
                        })
                      }
                    />
                  </div>
                  <div className="pk-field">
                    <label>7/12 Area (ha)</label>
                    <input
                      type="number"
                      value={parcel.area_712_ha ?? ""}
                      onChange={(e) => setParcel({ ...parcel, area_712_ha: Number(e.target.value) })}
                    />
                  </div>
                </div>

                <div style={{ margin: "10px 0" }}>
                  <button className="pk-btn secondary" type="button" onClick={() => setStep(2)}>
                    {t("farmer.selectFarmOnMap")}
                  </button>
                </div>

                <div className="pk-card-title">{t("farmer.govtRecords")}</div>
                <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginBottom: 8 }}>{t("farmer.govtRecordsHint")}</div>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  {(govtLinks.data || []).map((l) => (
                    <button key={l.id} className="pk-btn secondary" type="button" onClick={() => window.open(l.url, "_blank")}>
                      {l.label_en}
                    </button>
                  ))}
                </div>
              </>
            )}
          </div>

          {areaMismatch && (
            <div className="pk-checklist-item" style={{ background: "var(--pk-amber-light, #fef3c7)", color: "var(--pk-amber-text, #92400e)", marginBottom: 10 }}>
              <div>{areaMismatch.message}</div>
              <button
                className="pk-btn secondary"
                type="button"
                style={{ marginTop: 6 }}
                disabled={saving}
                onClick={() => saveStep1(true)}
              >
                {t("farmer.confirmAreaMismatchAndSave")}
              </button>
            </div>
          )}

          <div style={{ display: "flex", justifyContent: "flex-end" }}>
            <button className="pk-btn" onClick={() => saveStep1()} disabled={saving}>
              {saving ? t("common.saving") : t("common.continue")}
            </button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div>
          <div className="pk-card">
            <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 10, flexWrap: "wrap" }}>
              <button
                className="pk-btn secondary"
                type="button"
                disabled={surveyLookupBusy || !parcel.district_id || !parcel.taluka_id || !parcel.village_id || !parcel.survey_gat_no}
                onClick={async () => {
                  setSurveyLookupError(null);
                  setSurveyLookupBusy(true);
                  try {
                    const result = await api.get<{ corners: Corner[]; area_ha: number | null }>(
                      `/api/land-parcels/survey-lookup?district_id=${parcel.district_id}&taluka_id=${parcel.taluka_id}` +
                        `&village_id=${parcel.village_id}&survey_no=${encodeURIComponent(parcel.survey_gat_no || "")}`
                    );
                    setParcel({ ...parcel, corners: result.corners });
                    setCornersSource("legiscore_lookup");
                  } catch (e: any) {
                    setSurveyLookupError(e.message || "Could not fetch this plot's corners.");
                  } finally {
                    setSurveyLookupBusy(false);
                  }
                }}
              >
                {surveyLookupBusy ? t("common.loading") : t("farmer.fetchFromSurveyNo")}
              </button>
              <span style={{ fontSize: 11.5, color: "var(--pk-text-muted)" }}>{t("farmer.fetchFromSurveyNoHint")}</span>
            </div>
            {surveyLookupError && (
              <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 10 }}>
                {surveyLookupError}
              </div>
            )}
            <FieldMap
              corners={parcel.corners}
              suggestedCenter={villageCenter}
              parcelId={parcel.id}
              boundaryLocked={parcel.original_boundary_locked}
              boundarySource={parcel.boundary_source}
              boundaryVerificationStatus={parcel.boundary_verification_status}
              onChange={(corners) => {
                setCornersSource("manual_satellite");
                setParcel({ ...parcel, corners });
              }}
              onClear={async () => {
                if (!parcel.id) return;
                const p = await api.put<LandParcel>(`/api/land-parcels/${parcel.id}/corners`, { corners: [] });
                setParcel(p);
              }}
              onSelectionsChanged={() => setSelectionsVersion((v) => v + 1)}
            />
            <div style={{ marginTop: 10 }}>
              <button
                className="pk-btn secondary"
                type="button"
                disabled={cornersSaving}
                onClick={async () => {
                  if (!parcel.id) return;
                  setCornersSaving(true);
                  try {
                    const p = await saveCorners(parcel.id, false);
                    if (p) setParcel(p);
                  } catch (e: any) {
                    setError(e.message);
                  } finally {
                    setCornersSaving(false);
                  }
                }}
              >
                {cornersSaving ? t("common.saving") : t("common.save")}
              </button>
              {parcel.area_map_ha != null && parcel.corners.length >= 3 && (
                <span style={{ marginLeft: 10, fontSize: 12.5 }}>
                  7/12: <b>{parcel.area_712_ha ?? "-"} ha</b> · Map: <b>{parcel.area_map_ha} ha</b>
                </span>
              )}
            </div>
            {areaMismatch && (
              <div className="pk-checklist-item" style={{ background: "var(--pk-amber-light, #fef3c7)", color: "var(--pk-amber-text, #92400e)", marginTop: 8 }}>
                <div>{areaMismatch.message}</div>
                <button
                  className="pk-btn secondary"
                  type="button"
                  style={{ marginTop: 6 }}
                  disabled={cornersSaving}
                  onClick={async () => {
                    if (!parcel.id) return;
                    setCornersSaving(true);
                    try {
                      const p = await saveCorners(parcel.id, true);
                      if (p) setParcel(p);
                    } catch (e: any) {
                      setError(e.message);
                    } finally {
                      setCornersSaving(false);
                    }
                  }}
                >
                  {t("farmer.confirmAreaMismatchAndSave")}
                </button>
              </div>
            )}
            {!areaMismatch && (parcel.boundary_warnings?.length ?? 0) > 0 && (
              <div className="pk-checklist-item" style={{ background: "var(--pk-amber-light, #fef3c7)", color: "var(--pk-amber-text, #92400e)", marginTop: 8 }}>
                {parcel.boundary_warnings!.map((w: string, i: number) => (
                  <div key={i}>{w}</div>
                ))}
              </div>
            )}
            {areaMismatchWarning(parcel.area_712_ha, parcel.area_map_ha) && (
              <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginTop: 8 }}>
                {areaMismatchWarning(parcel.area_712_ha, parcel.area_map_ha)}
              </div>
            )}
          </div>

          {schemeFile.id && (
            <div className="pk-card">
              <DesignPanel
                schemeFileId={schemeFile.id}
                designId={designId}
                landParcelId={parcel.id}
                selectionsVersion={selectionsVersion}
                onDesignCreated={setDesignId}
                onBoqChanged={setBoqItems}
              />
            </div>
          )}

          <div className="pk-card">
            {autoBoqNote && (
              <div style={{ fontSize: 11.5, color: "var(--pk-teal-dark)", marginBottom: 8 }}>{autoBoqNote}</div>
            )}
            {!lateralSpacingKey(schemeFile.row_spacing_m, schemeFile.plant_spacing_m) && (
              <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginBottom: 8 }}>
                Automatic pipe/lateral/valve fill only covers 1.50×0.60 m and 1.20×0.60 m spacing (the dealer's
                reference table) — pick one of those under Spacing on Step 1, or use Generate Design below /
                fill this list by hand for a custom spacing.
              </div>
            )}
            <BoqTable
              items={boqItems}
              onChange={saveBoq}
              productCategories={productCategories.data || []}
              manufacturingCompany={(companies.data || []).find((c) => c.id === schemeFile.manufacturing_company_id) || null}
              lateralSize={schemeFile.lateral_size}
            />
          </div>

          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <button className="pk-btn secondary" onClick={() => setStep(1)}>
              {t("common.previous")}
            </button>
            <button className="pk-btn" onClick={() => setStep(3)}>
              {t("common.continue")}
            </button>
          </div>
        </div>
      )}

      {step === 3 && (
        <div>
          <div className="pk-card">
            <div className="pk-card-title">{t("review.companyDealer")}</div>
            <div className="pk-field">
              <label>{t("review.manufacturingCompany")}</label>
              <select
                value={schemeFile.manufacturing_company_id ?? ""}
                onChange={(e) => setSchemeFile({ ...schemeFile, manufacturing_company_id: Number(e.target.value) })}
              >
                <option value="">--</option>
                {(companies.data || []).map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="pk-card">
            <div className="pk-card-title">{t("dashboard.newQuotation")}</div>
            {linkedQuotation && linkedQuotation.id < 0 ? (
              // Queued offline (see lib/offlineOutbox.ts) -- its totals are
              // computed server-side (GST, subsidy cap), so there's nothing
              // real to show yet; the Sync Status page tracks it meanwhile.
              <p style={{ color: "var(--pk-text-muted)" }}>{t("quotation.pendingSync")}</p>
            ) : linkedQuotation ? (
              <>
                <table className="pk-table" style={{ maxWidth: 420 }}>
                  <tbody>
                    <tr>
                      <td>{t("quotation.subtotal")}</td>
                      <td>₹{rupees(linkedQuotation.subtotal_paise)}</td>
                    </tr>
                    <tr>
                      <td>
                        {t("quotation.cgst")} ({linkedQuotation.cgst_pct}%)
                      </td>
                      <td>₹{rupees(linkedQuotation.cgst_paise)}</td>
                    </tr>
                    <tr>
                      <td>
                        {t("quotation.sgst")} ({linkedQuotation.sgst_pct}%)
                      </td>
                      <td>₹{rupees(linkedQuotation.sgst_paise)}</td>
                    </tr>
                    <tr>
                      <td>
                        <b>{t("quotation.grandTotal")}</b>
                      </td>
                      <td>
                        <b>₹{rupees(linkedQuotation.grand_total_paise)}</b>
                      </td>
                    </tr>
                    <tr>
                      <td>
                        {t("quotation.subsidy")} ({linkedQuotation.subsidy_pct}%)
                      </td>
                      <td>− ₹{rupees(linkedQuotation.subsidy_paise)}</td>
                    </tr>
                    <tr>
                      <td style={{ color: "var(--pk-danger)" }}>
                        <b>{t("quotation.farmerPayable")}</b>
                      </td>
                      <td style={{ color: "var(--pk-danger)" }}>
                        <b>₹{rupees(linkedQuotation.farmer_payable_paise)}</b>
                      </td>
                    </tr>
                  </tbody>
                </table>
                <div style={{ display: "flex", gap: 10, marginTop: 8 }}>
                  <button className="pk-btn secondary" type="button" onClick={() => navigate(`/quotations/${linkedQuotation.id}`)}>
                    {t("common.open")} {linkedQuotation.quotation_number}
                  </button>
                  <button
                    className="pk-btn secondary"
                    type="button"
                    onClick={() => window.open(api.printUrl(`/api/quotations/${linkedQuotation.id}/print`), "_blank")}
                  >
                    {t("common.print")}
                  </button>
                </div>
                <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 8 }}>
                  Tax Invoice is issued from this quotation after pre-sanction below is recorded — open the quotation
                  and use "Convert to Invoice" once it's approved.
                </div>
              </>
            ) : (
              <>
                {boqPreviewSubtotal > 0 && (
                  <div style={{ fontSize: 12, color: "var(--pk-text-muted)", marginBottom: 8 }}>
                    Material list subtotal so far: ₹{rupees(boqPreviewSubtotal)} (before GST/subsidy — generate the
                    quotation for the exact figures)
                  </div>
                )}
                <button className="pk-btn" type="button" onClick={createQuotationFromBoq} disabled={!boqItems.length || creatingQuotation}>
                  {creatingQuotation ? t("common.saving") : `${t("dashboard.newQuotation")} →`}
                </button>
                <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginTop: 8 }}>
                  Creates a quotation from this file's material list, priced at the rate card, with GST and subsidy
                  applied. Generate this first, then record pre-sanction below, then issue the Tax Invoice.
                </div>
              </>
            )}
          </div>

          {schemeFile.id && <FilingStatusSummaryPanel schemeFileId={schemeFile.id} />}

          {schemeFile.id && (
            <PresanctionPanel schemeFile={schemeFile as SchemeFile} onUpdated={(sf) => setSchemeFile(sf)} />
          )}

          {schemeFile.id && (
            <ApplicationStatusPanel
              schemeFile={schemeFile as SchemeFile}
              onUpdated={(sf) => setSchemeFile(sf)}
              quotedSubsidyPaise={linkedQuotation?.subsidy_paise}
            />
          )}

          <div className="pk-card">
            <div className="pk-card-title">{t("review.numbersDates")}</div>
            <div className="pk-field-grid">
              {[
                ["application_date", "Application Date", "date"],
                ["application_number", "Application Number (MahaDBT/PMKSY)", "text"],
                ["portal_reference", "Portal Reference / Acknowledgement No.", "text"],
                ["bill_number", "Bill Number", "text"],
                ["bill_date", "Bill Date", "date"],
                ["completion_date", "Completion Date", "date"],
                ["witness1_name", "Witness 1 — Name", "text"],
                ["witness1_village", "Witness 1 — Village", "text"],
                ["witness2_name", "Witness 2 — Name", "text"],
                ["witness2_village", "Witness 2 — Village", "text"],
              ].map(([key, label, type]) => (
                <div className="pk-field" key={key}>
                  <label>{label}</label>
                  <input
                    type={type}
                    value={(schemeFile as any)[key] || ""}
                    onChange={(e) => setSchemeFile({ ...schemeFile, [key]: e.target.value })}
                  />
                </div>
              ))}
            </div>
          </div>

          {checklist.length > 0 && (
            <div className="pk-card">
              <div className="pk-card-title">{t("review.stillToComplete")}</div>
              {checklist.map((c) => (
                <div className="pk-checklist-item" key={c}>
                  {t(`checklist.${c}`)}
                </div>
              ))}
            </div>
          )}

          {farmer.id && (
            <div className="pk-card">
              <DocumentsPanel farmerId={farmer.id} schemeFileId={schemeFile.id} />
            </div>
          )}

          {farmer.id && schemeFile.id && (
            <div className="pk-card">
              <RequiredDocumentChecklist schemeFileId={schemeFile.id} farmerId={farmer.id} />
            </div>
          )}

          {schemeFile.id && (
            <div className="pk-card">
              <DeliveryChallanPanel schemeFileId={schemeFile.id} />
            </div>
          )}

          {schemeFile.id && (
            <div className="pk-card">
              <PapersPanel schemeFileId={schemeFile.id} status={schemeFile.status} />
            </div>
          )}

          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <button className="pk-btn secondary" onClick={() => setStep(2)}>
              {t("common.previous")}
            </button>
            <div style={{ display: "flex", gap: 10 }}>
              <button className="pk-btn secondary" onClick={() => saveStep3(false)} disabled={saving}>
                {saving ? t("common.saving") : t("common.save")}
              </button>
              <button className="pk-btn" onClick={() => saveStep3(true)} disabled={saving}>
                {saving ? t("common.saving") : t("common.saveAndExit")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
