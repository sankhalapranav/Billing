import { NavLink } from "react-router-dom";
import { useTranslation } from "react-i18next";

type NavItem = { to: string; labelKey: string; icon: string };

// Flat list, not grouped under section headers -- matches the reference
// AgriFlow app's own sidebar (one continuous scrollable list), unlike
// this app's previous Sales/Scheme/Administration grouping. Every item
// here links to a real, working page -- several of the reference app's
// own sidebar item (Bill Format designer) has no page in this app yet
// and is deliberately NOT listed here rather than linked to nothing --
// see the conversation this was built from for that list.
const ITEMS: NavItem[] = [
  { to: "/suppliers", labelKey: "nav.suppliers", icon: "👥" },
  { to: "/farmers", labelKey: "nav.farmersDirectory", icon: "🧑" },
  { to: "/farmer-ledger", labelKey: "nav.farmerLedger", icon: "📒" },
  { to: "/print-documents", labelKey: "nav.printDocuments", icon: "🖨️" },
  { to: "/unit-converter", labelKey: "nav.unitConverter", icon: "🧮" },
  { to: "/vouchers", labelKey: "nav.vouchers", icon: "🧾" },
  { to: "/cash-voucher", labelKey: "nav.cashVoucher", icon: "💵" },
  { to: "/credit-debit-notes", labelKey: "nav.creditDebitNotes", icon: "📑" },
  { to: "/company-account", labelKey: "nav.companyAccount", icon: "🏢" },
  { to: "/gst-summary", labelKey: "nav.gstSummary", icon: "📊" },
  { to: "/tally-export", labelKey: "nav.tallyExport", icon: "⬇️" },
  { to: "/farmer-filing", labelKey: "nav.farmerFiling", icon: "👤" },
  { to: "/quotation-drafting", labelKey: "nav.quotationDrafting", icon: "🧾" },
  { to: "/quotations", labelKey: "nav.quotations", icon: "📋" },
  { to: "/quotation-settings", labelKey: "nav.quotationSettings", icon: "💲" },
  { to: "/stock-register", labelKey: "nav.stockRegister", icon: "📦" },
  { to: "/scheme-dashboard", labelKey: "nav.schemeDashboard", icon: "📊" },
  { to: "/purchase", labelKey: "nav.purchase", icon: "🛒" },
  { to: "/sales", labelKey: "nav.sales", icon: "💰" },
  { to: "/drip-layout", labelKey: "nav.dripLayout", icon: "💧" },
  { to: "/scheme-settings", labelKey: "nav.schemeSettings", icon: "⚙️" },
  { to: "/products", labelKey: "nav.products", icon: "🏷️" },
  { to: "/reports", labelKey: "nav.reports", icon: "📄" },
  { to: "/settings", labelKey: "nav.settings", icon: "🔧" },
];

function BrandMark() {
  // A water droplet on a rounded-square tile -- matches the reference
  // app's own icon treatment (icon style, not its brand name: this
  // project keeps its own "Pushkar Irrigation" identity throughout,
  // per README.md's "original branding rather than the reference
  // product's own branding" rule).
  return (
    <div className="pk-brand-tile">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path
          d="M12 2.5c4.2 5.6 8 10.6 8 15a8 8 0 1 1-16 0c0-4.4 3.8-9.4 8-15Z"
          fill="#fff"
        />
        <circle cx="10" cy="15.5" r="2" fill="#0d9488" />
      </svg>
    </div>
  );
}

export function Sidebar() {
  const { t } = useTranslation();
  return (
    <nav className="pk-sidebar">
      <NavLink to="/" end className="pk-sidebar-brand" style={{ textDecoration: "none" }}>
        <BrandMark />
        <div className="pk-brand-text">
          <div className="title">{t("app.title")}</div>
          <div className="subtitle">{t("app.version")}</div>
        </div>
      </NavLink>

      <div className="pk-nav-scroll">
        <NavLink to="/" end className={({ isActive }) => "pk-nav-link" + (isActive ? " active" : "")}>
          <span className="pk-nav-icon" aria-hidden="true">🏠</span>
          {t("nav.dashboard")}
        </NavLink>
        {ITEMS.map((item) => (
          <NavLink key={item.to} to={item.to} className={({ isActive }) => "pk-nav-link" + (isActive ? " active" : "")}>
            <span className="pk-nav-icon" aria-hidden="true">{item.icon}</span>
            {t(item.labelKey)}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
