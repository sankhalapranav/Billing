import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { usePendingSyncCount } from "../lib/useOutbox";

type NavItem = { to: string; labelKey: string; icon: string };
type NavGroup = { key: string; labelKey: string; icon: string; items: NavItem[] };

// Grouped into a collapsible tree, not the previous one-continuous-list
// sidebar -- 24 ungrouped links was too much to scan at a glance. Every
// item here links to a real, working page; only the grouping is new.
const GROUPS: NavGroup[] = [
  {
    key: "filing",
    labelKey: "nav.group.filing",
    icon: "🌱",
    items: [
      { to: "/farmer-filing", labelKey: "nav.farmerFiling", icon: "👤" },
      { to: "/scheme-dashboard", labelKey: "nav.schemeDashboard", icon: "📊" },
      { to: "/drip-layout", labelKey: "nav.dripLayout", icon: "💧" },
      { to: "/scheme-settings", labelKey: "nav.schemeSettings", icon: "⚙️" },
    ],
  },
  {
    key: "farmers",
    labelKey: "nav.group.farmers",
    icon: "🧑",
    items: [
      { to: "/farmers", labelKey: "nav.farmersDirectory", icon: "🧑" },
      { to: "/farmer-ledger", labelKey: "nav.farmerLedger", icon: "📒" },
    ],
  },
  {
    key: "billing",
    labelKey: "nav.group.billing",
    icon: "🧾",
    items: [
      { to: "/quotation-drafting", labelKey: "nav.quotationDrafting", icon: "🧾" },
      { to: "/quotations", labelKey: "nav.quotations", icon: "📋" },
      { to: "/cash-sale", labelKey: "nav.cashSale", icon: "🛍️" },
      { to: "/quotation-settings", labelKey: "nav.quotationSettings", icon: "💲" },
      { to: "/print-documents", labelKey: "nav.printDocuments", icon: "🖨️" },
    ],
  },
  {
    key: "stock",
    labelKey: "nav.group.stock",
    icon: "📦",
    items: [
      { to: "/purchase", labelKey: "nav.purchase", icon: "🛒" },
      { to: "/stock-register", labelKey: "nav.stockRegister", icon: "📦" },
      { to: "/suppliers", labelKey: "nav.suppliers", icon: "👥" },
      { to: "/products", labelKey: "nav.products", icon: "🏷️" },
    ],
  },
  {
    key: "sales",
    labelKey: "nav.group.sales",
    icon: "💰",
    items: [
      { to: "/sales", labelKey: "nav.sales", icon: "💰" },
      { to: "/vouchers", labelKey: "nav.vouchers", icon: "🧾" },
      { to: "/cash-voucher", labelKey: "nav.cashVoucher", icon: "💵" },
      { to: "/credit-debit-notes", labelKey: "nav.creditDebitNotes", icon: "📑" },
      { to: "/company-account", labelKey: "nav.companyAccount", icon: "🏢" },
    ],
  },
  {
    key: "reports",
    labelKey: "nav.group.reports",
    icon: "📊",
    items: [
      { to: "/gst-summary", labelKey: "nav.gstSummary", icon: "📊" },
      { to: "/tally-export", labelKey: "nav.tallyExport", icon: "⬇️" },
      { to: "/bill-format", labelKey: "nav.billFormat", icon: "📐" },
      { to: "/unit-converter", labelKey: "nav.unitConverter", icon: "🧮" },
      { to: "/reports", labelKey: "nav.reports", icon: "📄" },
    ],
  },
];

const EXPANDED_STORAGE_KEY = "pk-sidebar-expanded-groups";

function loadExpanded(): string[] | null {
  try {
    const raw = localStorage.getItem(EXPANDED_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function saveExpanded(keys: string[]) {
  try {
    localStorage.setItem(EXPANDED_STORAGE_KEY, JSON.stringify(keys));
  } catch {
    /* private window / blocked storage -- fine to no-op, it's just a per-viewer convenience */
  }
}

function closeDrawerOnMobile() {
  // Tapping a destination inside the drawer should also close it -- on a
  // phone screen (see index.css's max-width: 860px block) it's a full
  // off-canvas overlay sitting on top of the page the tap just navigated
  // to, so leaving it open would hide the very page just opened. A no-op
  // on a wide screen, where the sidebar isn't a drawer at all.
  if (window.innerWidth <= 860) {
    document.body.classList.add("pk-sidebar-collapsed");
  }
}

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
        <circle cx="10" cy="15.5" r="2" fill="#4338ca" />
      </svg>
    </div>
  );
}

export function Sidebar() {
  const { t } = useTranslation();
  const location = useLocation();
  const pendingSyncCount = usePendingSyncCount();

  const activeGroupKey =
    GROUPS.find((g) => g.items.some((i) => location.pathname.startsWith(i.to)))?.key ?? null;

  const [expanded, setExpanded] = useState<Set<string>>(() => {
    const stored = loadExpanded();
    if (stored) return new Set(activeGroupKey ? [...stored, activeGroupKey] : stored);
    return new Set(activeGroupKey ? [activeGroupKey] : []);
  });

  // Whichever group holds the page actually being viewed stays open --
  // covers both a fresh load on a deep link and a sidebar link click
  // whose target group the operator had collapsed elsewhere.
  useEffect(() => {
    if (activeGroupKey) {
      setExpanded((prev) => (prev.has(activeGroupKey) ? prev : new Set(prev).add(activeGroupKey)));
    }
  }, [activeGroupKey]);

  function toggle(key: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      saveExpanded([...next]);
      return next;
    });
  }

  return (
    <nav className="pk-sidebar">
      <NavLink to="/" end className="pk-sidebar-brand" style={{ textDecoration: "none" }} onClick={closeDrawerOnMobile}>
        <BrandMark />
        <div className="pk-brand-text">
          <div className="title">{t("app.title")}</div>
          <div className="subtitle">{t("app.version")}</div>
        </div>
      </NavLink>
      {/* Only shown on phone widths (see index.css), absolutely positioned
          over the brand row -- the backdrop tap and navigate-to-close
          behaviors both still work, but a visible close affordance is the
          discoverable one for anyone who hasn't used an off-canvas drawer
          before. */}
      <button
        type="button"
        className="pk-sidebar-close-btn"
        aria-label="Close menu"
        onClick={() => document.body.classList.add("pk-sidebar-collapsed")}
      >
        ✕
      </button>

      <div className="pk-nav-scroll">
        <NavLink
          to="/"
          end
          className={({ isActive }) => "pk-nav-link" + (isActive ? " active" : "")}
          onClick={closeDrawerOnMobile}
        >
          <span className="pk-nav-icon" aria-hidden="true">
            🏠
          </span>
          {t("nav.dashboard")}
        </NavLink>

        {GROUPS.map((group) => {
          const isOpen = expanded.has(group.key);
          const isGroupActive = group.key === activeGroupKey;
          return (
            <div className="pk-nav-group" key={group.key}>
              <button
                type="button"
                className={"pk-nav-group-header" + (isGroupActive ? " active" : "")}
                onClick={() => toggle(group.key)}
                aria-expanded={isOpen}
              >
                <span className="pk-nav-icon" aria-hidden="true">
                  {group.icon}
                </span>
                <span className="pk-nav-group-label">{t(group.labelKey)}</span>
                <span className={"pk-nav-chevron" + (isOpen ? " open" : "")} aria-hidden="true">
                  ▸
                </span>
              </button>
              {isOpen && (
                <div className="pk-nav-group-children">
                  {group.items.map((item) => (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      className={({ isActive }) => "pk-nav-link pk-nav-link-child" + (isActive ? " active" : "")}
                      onClick={closeDrawerOnMobile}
                    >
                      <span className="pk-nav-icon" aria-hidden="true">
                        {item.icon}
                      </span>
                      {t(item.labelKey)}
                    </NavLink>
                  ))}
                </div>
              )}
            </div>
          );
        })}

        <div className="pk-nav-divider" />
        <NavLink
          to="/sync-status"
          className={({ isActive }) => "pk-nav-link" + (isActive ? " active" : "")}
          onClick={closeDrawerOnMobile}
        >
          <span className="pk-nav-icon" aria-hidden="true">
            🔄
          </span>
          {t("nav.syncStatus")}
          {pendingSyncCount > 0 && (
            <span className="pk-badge pk-badge--amber" style={{ marginLeft: "auto" }}>
              {pendingSyncCount}
            </span>
          )}
        </NavLink>
        <NavLink
          to="/settings"
          className={({ isActive }) => "pk-nav-link" + (isActive ? " active" : "")}
          onClick={closeDrawerOnMobile}
        >
          <span className="pk-nav-icon" aria-hidden="true">
            🔧
          </span>
          {t("nav.settings")}
        </NavLink>
      </div>
    </nav>
  );
}
