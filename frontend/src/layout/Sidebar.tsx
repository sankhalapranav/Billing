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

export function Sidebar() {
  const { t } = useTranslation();
  return (
    <nav className="pk-sidebar">
      <div className="pk-sidebar-brand">
        <div className="auspicious">{t("app.auspicious")}</div>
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
