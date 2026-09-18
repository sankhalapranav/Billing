import { NavLink } from "react-router-dom";
import { useTranslation } from "react-i18next";

type NavItem = { to: string; labelKey: string };
type NavSection = { labelKey: string; items: NavItem[] };

const SECTIONS: NavSection[] = [
  {
    labelKey: "nav.main",
    items: [
      { to: "/quotation-drafting", labelKey: "nav.quotationDrafting" },
      { to: "/quotations", labelKey: "nav.quotations" },
      { to: "/quotation-settings", labelKey: "nav.quotationSettings" },
    ],
  },
  {
    labelKey: "nav.scheme",
    items: [
      { to: "/scheme-dashboard", labelKey: "nav.schemeDashboard" },
      { to: "/purchase", labelKey: "nav.purchase" },
      { to: "/sales", labelKey: "nav.sales" },
      { to: "/stock-register", labelKey: "nav.stockRegister" },
      { to: "/farmer-filing", labelKey: "nav.farmerFiling" },
      { to: "/drip-layout", labelKey: "nav.dripLayout" },
      { to: "/scheme-settings", labelKey: "nav.schemeSettings" },
    ],
  },
  {
    labelKey: "nav.administration",
    items: [
      { to: "/products", labelKey: "nav.products" },
      { to: "/suppliers", labelKey: "nav.suppliers" },
      { to: "/reports", labelKey: "nav.reports" },
      { to: "/settings", labelKey: "nav.settings" },
    ],
  },
];

function BrandMark() {
  return (
    <svg width="34" height="34" viewBox="0 0 34 34" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="pk-brand-grad" x1="0" y1="0" x2="34" y2="34" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#2dd4bf" />
          <stop offset="1" stopColor="#0ea5e9" />
        </linearGradient>
      </defs>
      <circle cx="17" cy="17" r="17" fill="url(#pk-brand-grad)" />
      <path
        d="M17 6.5c3.6 4.9 7 9.3 7 13.2a7 7 0 1 1-14 0c0-3.9 3.4-8.3 7-13.2Z"
        fill="#fff"
        fillOpacity="0.95"
      />
    </svg>
  );
}

export function Sidebar() {
  const { t } = useTranslation();
  return (
    <nav className="pk-sidebar">
      <div className="pk-sidebar-brand">
        <BrandMark />
        <div className="title">{t("app.title")}</div>
        <div className="subtitle">{t("app.subtitle")}</div>
      </div>
      <NavLink to="/" end className={({ isActive }) => "pk-nav-link" + (isActive ? " active" : "")}>
        {t("nav.dashboard")}
      </NavLink>
      {SECTIONS.map((section) => (
        <div key={section.labelKey}>
          <div className="pk-nav-section-label">{t(section.labelKey)}</div>
          {section.items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => "pk-nav-link" + (isActive ? " active" : "")}
            >
              {t(item.labelKey)}
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  );
}
