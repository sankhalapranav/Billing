import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router-dom";
import { useState } from "react";
import { Menu, Home, Search, Building2 } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { useBusiness } from "../business/BusinessContext";
import { ProfileDropdown } from "./ProfileDropdown";
import { APP_NAME, APP_SUBTITLE } from "../branding";

// Maps the current route to a page title + English subtitle, the same
// "title + small subtitle" pattern the reference app's own top bar uses
// next to its hamburger/home icons (e.g. "शेतकरी यादी  Farmers").
const PAGE_TITLES: Record<string, [string, string]> = {
  "/": ["nav.dashboard", "Dashboard"],
  "/suppliers": ["nav.suppliers", "Suppliers"],
  "/farmers": ["nav.farmersDirectory", "Farmers"],
  "/farmer-ledger": ["nav.farmerLedger", "Farmer Account"],
  "/print-documents": ["nav.printDocuments", "Print Documents"],
  "/unit-converter": ["nav.unitConverter", "Unit Converter"],
  "/vouchers": ["nav.vouchers", "Receipts & Vouchers"],
  "/cash-voucher": ["nav.cashVoucher", "Cash Voucher"],
  "/credit-debit-notes": ["nav.creditDebitNotes", "Credit/Debit Notes"],
  "/company-account": ["nav.companyAccount", "Company Account"],
  "/gst-summary": ["nav.gstSummary", "GST Summary"],
  "/subsidy-receivable": ["nav.subsidyReceivable", "Subsidy Receivable"],
  "/tally-export": ["nav.tallyExport", "Tally Export"],
  "/bill-format": ["nav.billFormat", "Bill Format"],
  "/farmer-filing": ["nav.farmerFiling", "Farmer Filing"],
  "/quotation-drafting": ["nav.quotationDrafting", "Quotation Drafting"],
  "/quotations": ["nav.quotations", "Quotations"],
  "/quotation-settings": ["nav.quotationSettings", "Quotation Settings"],
  "/cash-sale": ["nav.cashSale", "Cash Bill"],
  "/invoices": ["nav.sales", "Tax Invoice"],
  "/sync-status": ["nav.syncStatus", "Sync Status"],
  "/stock-register": ["nav.stockRegister", "Stock Book"],
  "/scheme-dashboard": ["nav.schemeDashboard", "Scheme Dashboard"],
  "/purchase": ["nav.purchase", "Purchase"],
  "/sales": ["nav.sales", "Sales"],
  "/drip-layout": ["nav.dripLayout", "Drip Layout"],
  "/scheme-settings": ["nav.schemeSettings", "Scheme Settings"],
  "/products": ["nav.products", "Products"],
  "/reports": ["nav.reports", "Reports"],
  "/settings": ["nav.settings", "Settings"],
  "/my-profile": ["nav.myProfile", "My Profile"],
  "/company-profile": ["nav.companyProfile", "Company Profile"],
  "/search": ["common.search", "Search"],
};

function pageTitleFor(pathname: string): [string, string] {
  if (PAGE_TITLES[pathname]) return PAGE_TITLES[pathname];
  // Dynamic routes (e.g. /quotations/:id) fall back to their list page's title.
  const base = "/" + pathname.split("/")[1];
  return PAGE_TITLES[base] ?? ["nav.dashboard", ""];
}

function todayLabel(locale: string) {
  return new Date().toLocaleDateString(locale === "mr" ? "en-GB" : "en-GB", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

export function TopBar() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuth();
  const { businesses, activeBusiness, switchBusiness } = useBusiness();
  const [query, setQuery] = useState("");

  function onSearch(e: React.FormEvent) {
    e.preventDefault();
    if (query.trim()) navigate(`/search?q=${encodeURIComponent(query.trim())}`);
  }

  const [titleKey, titleSub] = pageTitleFor(location.pathname);

  return (
    <header className="pk-topbar">
      <button
        type="button"
        className="pk-topbar-icon-btn"
        aria-label="Toggle menu"
        onClick={() => document.body.classList.toggle("pk-sidebar-collapsed")}
      >
        <Menu size={17} />
      </button>
      {/* Hidden on phone widths (see index.css) -- redundant there with the
          drawer's own Dashboard link, and dropping it is what keeps the
          title/language/user cluster fitting on one tidy row instead of
          wrapping into the cramped, disjointed layout this used to have. */}
      <button type="button" className="pk-topbar-icon-btn pk-topbar-home-btn" aria-label="Home" onClick={() => navigate("/")}>
        <Home size={17} />
      </button>
      {/* The application's own identity -- "Irrigo ERP", never a
          business's shop/company name (that's the chip on the right,
          below) -- hidden on phone widths (see index.css) where the
          sidebar drawer already carries the same brand. */}
      <div className="pk-topbar-brand">
        <span className="pk-topbar-brand-name">{APP_NAME}</span>
        <span className="pk-topbar-brand-subtitle">{APP_SUBTITLE}</span>
      </div>
      <div className="pk-topbar-title">
        <span className="main">{t(titleKey)}</span>
        {titleSub && <span className="sub">{titleSub}</span>}
      </div>

      <form onSubmit={onSearch} className="pk-topbar-search-form">
        <div className="pk-search-wrap">
          <Search size={15} className="pk-search-icon" aria-hidden="true" />
          <input
            className="pk-search"
            placeholder={t("common.search") + "..."}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </form>

      <div className="pk-topbar-date">{todayLabel(i18n.language)}</div>

      {/* Hidden entirely for an account with only one business -- the
          common case today -- so this never adds clutter for a shop
          that hasn't registered a second one. */}
      {businesses.length > 1 && activeBusiness && (
        <select
          className="pk-topbar-select"
          value={String(activeBusiness.id)}
          onChange={(e) => {
            if (e.target.value === "__register__") navigate("/register-business");
            else switchBusiness(Number(e.target.value));
          }}
          aria-label="Active business"
          title="Switch business"
        >
          {businesses.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
          <option value="__register__">+ Register another business</option>
        </select>
      )}

      <select
        className="pk-topbar-select"
        value={i18n.language}
        onChange={(e) => i18n.changeLanguage(e.target.value)}
        aria-label="Language"
      >
        <option value="en">{t("language.english")}</option>
        <option value="mr">{t("language.marathi")}</option>
      </select>

      {user && (
        <div className="pk-user-chip">
          {/* Always available, even with just one business today -- the
              only route in for an owner who wants to register a second,
              separate one (see RegisterBusiness.tsx). The dropdown above
              only appears once there's actually more than one to switch
              between. */}
          <button
            type="button"
            className="pk-topbar-icon-btn"
            aria-label="Register another business"
            title="Register another business"
            onClick={() => navigate("/register-business")}
          >
            <Building2 size={16} />
          </button>
          <ProfileDropdown />
        </div>
      )}
    </header>
  );
}
