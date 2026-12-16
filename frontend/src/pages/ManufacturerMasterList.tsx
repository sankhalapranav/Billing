import { Fragment, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useBusiness } from "../business/BusinessContext";
import { hasCapability } from "../business/permissions";
import type { AuthorizedManufacturer, ManufacturerMasterEntry } from "../api/types";

const PAGE_SIZE = 25;

// Fetches everything in one shot -- the shared master is reference data
// (174 rows as shipped), not something that grows the way a business's
// own farmers/purchases do, so one request plus client-side
// search/pagination is simpler and just as responsive as paging through
// the backend would be. The backend's own search/contact_person/mobile/
// pin_code/limit params (manufacturer_master.py) still exist and are
// exercised by the backend's own tests -- this page just doesn't need
// four separate round-trips to use them.
const FETCH_ALL_LIMIT = 500;

// There is no district field anywhere in this master -- the source
// sheet's own notes say district (like GSTIN and CML) was deliberately
// left blank, never invented (see backend/app/seed.py::
// _seed_manufacturer_master's docstring). pin_code_candidates is the
// closest thing on file, and it's exactly that -- candidates, not a
// single clean value -- so this page offers a PIN-code search, never a
// "district" filter that would have to be guessed from it.
export default function ManufacturerMasterList() {
  const { t } = useTranslation();
  const { activeBusiness } = useBusiness();
  const canAuthorize = hasCapability(activeBusiness?.role, "manage_settings");

  const [entries, setEntries] = useState<ManufacturerMasterEntry[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [authorized, setAuthorized] = useState<AuthorizedManufacturer[] | null>(null);
  const [gstin, setGstin] = useState<string | null>(null);

  const [nameSearch, setNameSearch] = useState("");
  const [contactSearch, setContactSearch] = useState("");
  const [mobileSearch, setMobileSearch] = useState("");
  const [pinSearch, setPinSearch] = useState("");
  const [page, setPage] = useState(1);

  const [detailId, setDetailId] = useState<number | null>(null);
  const [actionBusyId, setActionBusyId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<ManufacturerMasterEntry[]>(`/api/manufacturer-master?limit=${FETCH_ALL_LIMIT}`)
      .then(setEntries)
      .catch((e) => setLoadError(e.message || "Could not load the manufacturer master list."));
  }, []);

  function loadAuthorized() {
    if (!activeBusiness) return;
    api.get<AuthorizedManufacturer[]>(`/api/businesses/${activeBusiness.id}/authorized-manufacturers`).then(setAuthorized);
    api.get<{ gstin: string | null }>("/api/settings").then((s) => setGstin(s.gstin || null));
  }

  useEffect(() => {
    loadAuthorized();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeBusiness?.id]);

  // Reset to page 1 whenever any search box changes -- otherwise a
  // narrower result set can land on a now out-of-range page and show an
  // empty table that looks broken rather than just "back to page 1".
  useEffect(() => {
    setPage(1);
  }, [nameSearch, contactSearch, mobileSearch, pinSearch]);

  const filtered = useMemo(() => {
    if (!entries) return [];
    const name = nameSearch.trim().toLowerCase();
    const contact = contactSearch.trim().toLowerCase();
    const mobile = mobileSearch.trim().toLowerCase();
    const pin = pinSearch.trim().toLowerCase();
    return entries.filter(
      (m) =>
        (!name || m.name.toLowerCase().includes(name)) &&
        (!contact || (m.contact_person || "").toLowerCase().includes(contact)) &&
        (!mobile || (m.mobile || "").toLowerCase().includes(mobile)) &&
        (!pin || (m.pin_code_candidates || "").toLowerCase().includes(pin))
    );
  }, [entries, nameSearch, contactSearch, mobileSearch, pinSearch]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const pageSafe = Math.min(page, totalPages);
  const pageRows = filtered.slice((pageSafe - 1) * PAGE_SIZE, pageSafe * PAGE_SIZE);

  const authorizedMasterIds = new Set((authorized || []).map((a) => a.manufacturer_master_id));
  const atCap = (authorized || []).length >= 2;

  async function authorize(masterId: number) {
    if (!activeBusiness) return;
    setActionError(null);
    setActionBusyId(masterId);
    try {
      await api.post(`/api/businesses/${activeBusiness.id}/authorized-manufacturers`, { manufacturer_master_id: masterId });
      loadAuthorized();
    } catch (e: any) {
      setActionError(e.message || "Could not authorise that manufacturer.");
    } finally {
      setActionBusyId(null);
    }
  }

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("manufacturerMaster.title")}</h1>
      </div>

      <div className="pk-card" style={{ marginBottom: 14 }}>
        <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>{t("manufacturerMaster.subtitle")}</div>
        <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginTop: 4 }}>
          {entries ? t("manufacturerMaster.countLine", { count: entries.length }) : ""}
        </div>
      </div>

      {loadError && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 12 }}>
          {loadError}
        </div>
      )}

      {canAuthorize && activeBusiness && (
        <div className="pk-card" style={{ marginBottom: 14, fontSize: 12.5 }}>
          <b>{t("manufacturerMaster.authorizedCount", { count: (authorized || []).length })}</b>{" "}
          {!gstin && <span style={{ color: "var(--pk-text-muted)" }}> -- {t("manufacturerMaster.noGstin")}</span>}
          {gstin && atCap && <span style={{ color: "var(--pk-text-muted)" }}> -- {t("manufacturerMaster.atCap")}</span>}
          <Link to="/settings" style={{ marginLeft: 8 }}>
            {t("manufacturerMaster.manageInSettings")}
          </Link>
        </div>
      )}

      {actionError && (
        <div className="pk-checklist-item" style={{ background: "var(--pk-rose-light)", color: "var(--pk-danger)", marginBottom: 12 }}>
          {actionError}
        </div>
      )}

      <div className="pk-card" style={{ marginBottom: 14 }}>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>{t("manufacturerMaster.searchName")}</label>
            <input value={nameSearch} onChange={(e) => setNameSearch(e.target.value)} placeholder={t("manufacturerMaster.searchNamePlaceholder") || ""} />
          </div>
          <div className="pk-field">
            <label>{t("manufacturerMaster.searchContact")}</label>
            <input value={contactSearch} onChange={(e) => setContactSearch(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>{t("manufacturerMaster.searchMobile")}</label>
            <input value={mobileSearch} onChange={(e) => setMobileSearch(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>{t("manufacturerMaster.searchPin")}</label>
            <input value={pinSearch} onChange={(e) => setPinSearch(e.target.value)} />
          </div>
        </div>
      </div>

      <div className="pk-card">
        {entries === null && !loadError ? (
          <div style={{ fontSize: 13, color: "var(--pk-text-muted)" }}>{t("common.loading")}</div>
        ) : filtered.length === 0 ? (
          <div style={{ fontSize: 13, color: "var(--pk-text-muted)" }}>{t("manufacturerMaster.noResults")}</div>
        ) : (
          <>
            <table className="pk-table">
              <thead>
                <tr>
                  <th>{t("manufacturerMaster.colSrNo")}</th>
                  <th>{t("manufacturerMaster.colName")}</th>
                  <th>{t("manufacturerMaster.colAddress")}</th>
                  <th>{t("manufacturerMaster.colContact")}</th>
                  <th>{t("manufacturerMaster.colMobile")}</th>
                  <th>{t("manufacturerMaster.colEmail")}</th>
                  <th>{t("manufacturerMaster.colPan")}</th>
                  <th>{t("manufacturerMaster.colPin")}</th>
                  <th>{t("manufacturerMaster.colReview")}</th>
                  <th>{t("manufacturerMaster.colActive")}</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {pageRows.map((m, i) => (
                  <Fragment key={m.id}>
                    <tr>
                      <td data-label={t("manufacturerMaster.colSrNo")}>{(pageSafe - 1) * PAGE_SIZE + i + 1}</td>
                      <td data-label={t("manufacturerMaster.colName")}>
                        {m.name}
                        {authorizedMasterIds.has(m.id) && (
                          <span className="pk-badge" style={{ marginLeft: 6, background: "var(--pk-teal-light)" }}>
                            {t("manufacturerMaster.authorized")}
                          </span>
                        )}
                      </td>
                      <td data-label={t("manufacturerMaster.colAddress")} style={{ maxWidth: 220, whiteSpace: "normal" }}>
                        {m.address || "-"}
                      </td>
                      <td data-label={t("manufacturerMaster.colContact")}>{m.contact_person || "-"}</td>
                      <td data-label={t("manufacturerMaster.colMobile")}>{m.mobile || "-"}</td>
                      <td data-label={t("manufacturerMaster.colEmail")}>{m.email || "-"}</td>
                      <td data-label={t("manufacturerMaster.colPan")}>{m.pan || "-"}</td>
                      <td data-label={t("manufacturerMaster.colPin")}>{m.pin_code_candidates || "-"}</td>
                      <td data-label={t("manufacturerMaster.colReview")}>{m.review_status}</td>
                      <td data-label={t("manufacturerMaster.colActive")}>{m.active_status}</td>
                      <td style={{ display: "flex", gap: 6, justifyContent: "flex-end" }}>
                        <button className="pk-btn secondary" type="button" style={{ padding: "3px 8px", fontSize: 12 }} onClick={() => setDetailId(detailId === m.id ? null : m.id)}>
                          {detailId === m.id ? t("common.close") : t("manufacturerMaster.viewDetails")}
                        </button>
                        {canAuthorize && !authorizedMasterIds.has(m.id) && gstin && !atCap && (
                          <button
                            className="pk-btn secondary"
                            type="button"
                            style={{ padding: "3px 8px", fontSize: 12 }}
                            disabled={actionBusyId === m.id}
                            onClick={() => authorize(m.id)}
                          >
                            {actionBusyId === m.id ? t("common.saving") : t("manufacturerMaster.authorize")}
                          </button>
                        )}
                      </td>
                    </tr>
                    {detailId === m.id && (
                      <tr>
                        <td colSpan={11} style={{ background: "var(--pk-bg)" }}>
                          <div style={{ fontSize: 12.5, padding: "6px 4px", display: "grid", gridTemplateColumns: "140px 1fr", rowGap: 4 }}>
                            <b>{t("manufacturerMaster.colSrNo")}</b>
                            <span>{m.source_sr_no ?? "-"}</span>
                            <b>{t("manufacturerMaster.colName")}</b>
                            <span>{m.name}</span>
                            <b>{t("manufacturerMaster.colAddress")}</b>
                            <span>{m.address || "-"}</span>
                            <b>{t("manufacturerMaster.colContact")}</b>
                            <span>{m.contact_person || "-"}</span>
                            <b>{t("manufacturerMaster.colMobile")}</b>
                            <span>{m.mobile || "-"}</span>
                            <b>{t("manufacturerMaster.colEmail")}</b>
                            <span>{m.email || "-"}</span>
                            <b>{t("manufacturerMaster.colPan")}</b>
                            <span>{m.pan || "-"}</span>
                            <b>{t("manufacturerMaster.colPin")}</b>
                            <span>{m.pin_code_candidates || "-"}</span>
                            <b>{t("manufacturerMaster.colReview")}</b>
                            <span>{m.review_status}</span>
                            <b>{t("manufacturerMaster.colActive")}</b>
                            <span>{m.active_status}</span>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 10, fontSize: 12.5 }}>
              <span style={{ color: "var(--pk-text-muted)" }}>
                {t("manufacturerMaster.pageInfo", {
                  from: filtered.length === 0 ? 0 : (pageSafe - 1) * PAGE_SIZE + 1,
                  to: Math.min(pageSafe * PAGE_SIZE, filtered.length),
                  total: filtered.length,
                })}
              </span>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="pk-btn secondary" type="button" disabled={pageSafe <= 1} onClick={() => setPage(pageSafe - 1)}>
                  {t("common.previous")}
                </button>
                <span style={{ alignSelf: "center" }}>
                  {pageSafe} / {totalPages}
                </span>
                <button className="pk-btn secondary" type="button" disabled={pageSafe >= totalPages} onClick={() => setPage(pageSafe + 1)}>
                  {t("common.next")}
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
