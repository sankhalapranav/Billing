import { NavLink } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { LayoutDashboard, UserPlus, FileText, ShoppingBag, Menu } from "lucide-react";

// Phone-only (see index.css's max-width: 860px block) -- the four
// destinations used all day get a direct tap instead of two (open drawer,
// then find the link); everything else stays in the drawer, which "More"
// opens. Never shown at the same time as the drawer itself (index.css
// hides it while body.pk-sidebar-collapsed is absent), so the two
// navigation surfaces never compete for the same tap.
export function BottomNav() {
  const { t } = useTranslation();

  return (
    <nav className="pk-bottom-nav" aria-label="Primary">
      <NavLink to="/" end className={({ isActive }) => "pk-bottom-nav-item" + (isActive ? " active" : "")}>
        <LayoutDashboard />
        {t("nav.dashboard")}
      </NavLink>
      <NavLink to="/farmers" className={({ isActive }) => "pk-bottom-nav-item" + (isActive ? " active" : "")}>
        <UserPlus />
        {t("nav.farmersDirectory")}
      </NavLink>
      <NavLink to="/quotations" className={({ isActive }) => "pk-bottom-nav-item" + (isActive ? " active" : "")}>
        <FileText />
        {t("nav.quotations")}
      </NavLink>
      <NavLink to="/purchase" className={({ isActive }) => "pk-bottom-nav-item" + (isActive ? " active" : "")}>
        <ShoppingBag />
        {t("nav.purchase")}
      </NavLink>
      <button
        type="button"
        className="pk-bottom-nav-item more"
        onClick={() => document.body.classList.remove("pk-sidebar-collapsed")}
      >
        <Menu />
        {t("common.more")}
      </button>
    </nav>
  );
}
