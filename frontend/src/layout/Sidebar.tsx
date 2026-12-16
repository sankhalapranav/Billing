import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  LayoutDashboard,
  UserPlus,
  Users,
  BookOpen,
  Landmark,
  LayoutGrid,
  SlidersHorizontal,
  Droplets,
  FilePlus2,
  FileText,
  Receipt,
  ShoppingCart,
  Wallet,
  Printer,
  LayoutTemplate,
  Settings2,
  PackageSearch,
  ShoppingBag,
  Boxes,
  Truck,
  Tags,
  Building2,
  Banknote,
  Coins,
  FileSignature,
  BarChart3,
  Percent,
  Download,
  FileBarChart,
  Calculator,
  RefreshCw,
  Settings,
  Factory,
  type LucideIcon,
} from "lucide-react";
import { usePendingSyncCount } from "../lib/useOutbox";
import { APP_NAME } from "../branding";

type NavItem = { to: string; labelKey: string; icon: LucideIcon };
type NavGroup = { key: string; labelKey: string; icon: LucideIcon; items: NavItem[] };

// Grouped per the ERP redesign brief's own navigation structure (PART
// 6.1) -- every item here links to a real, working page; only the
// grouping and icons are new.
const GROUPS: NavGroup[] = [
  {
    key: "farmerManagement",
    labelKey: "nav.group.farmerManagement",
    icon: Users,
    items: [
      { to: "/farmer-filing", labelKey: "nav.farmerFiling", icon: FileText },
      { to: "/farmers", labelKey: "nav.farmersDirectory", icon: UserPlus },
      { to: "/farmer-ledger", labelKey: "nav.farmerLedger", icon: BookOpen },
    ],
  },
  {
    key: "schemes",
    labelKey: "nav.group.schemes",
    icon: Landmark,
    items: [
      { to: "/scheme-dashboard", labelKey: "nav.schemeDashboard", icon: LayoutGrid },
      { to: "/scheme-settings", labelKey: "nav.schemeSettings", icon: SlidersHorizontal },
    ],
  },
  {
    key: "dripDesign",
    labelKey: "nav.group.dripDesign",
    icon: Droplets,
    items: [{ to: "/drip-layout", labelKey: "nav.dripLayout", icon: Droplets }],
  },
  {
    key: "billing",
    labelKey: "nav.group.billing",
    icon: Receipt,
    items: [
      { to: "/quotation-drafting", labelKey: "nav.quotationDrafting", icon: FilePlus2 },
      { to: "/quotations", labelKey: "nav.quotations", icon: FileText },
      { to: "/sales", labelKey: "nav.sales", icon: ShoppingCart },
      { to: "/cash-sale", labelKey: "nav.cashSale", icon: Wallet },
      { to: "/print-documents", labelKey: "nav.printDocuments", icon: Printer },
      { to: "/bill-format", labelKey: "nav.billFormat", icon: LayoutTemplate },
      { to: "/quotation-settings", labelKey: "nav.quotationSettings", icon: Settings2 },
    ],
  },
  {
    key: "inventory",
    labelKey: "nav.group.inventory",
    icon: PackageSearch,
    items: [
      { to: "/purchase", labelKey: "nav.purchase", icon: ShoppingBag },
      { to: "/stock-register", labelKey: "nav.stockRegister", icon: Boxes },
      { to: "/suppliers", labelKey: "nav.suppliers", icon: Truck },
      { to: "/products", labelKey: "nav.products", icon: Tags },
    ],
  },
  {
    key: "accounts",
    labelKey: "nav.group.accounts",
    icon: Banknote,
    items: [
      { to: "/company-account", labelKey: "nav.companyAccount", icon: Building2 },
      { to: "/vouchers", labelKey: "nav.vouchers", icon: Receipt },
      { to: "/cash-voucher", labelKey: "nav.cashVoucher", icon: Coins },
      { to: "/credit-debit-notes", labelKey: "nav.creditDebitNotes", icon: FileSignature },
    ],
  },
  {
    key: "manufacturers",
    labelKey: "nav.group.manufacturers",
    icon: Factory,
    items: [{ to: "/manufacturer-master", labelKey: "nav.manufacturerMaster", icon: Factory }],
  },
  {
    key: "reports",
    labelKey: "nav.group.reports",
    icon: BarChart3,
    items: [
      { to: "/gst-summary", labelKey: "nav.gstSummary", icon: Percent },
      { to: "/subsidy-receivable", labelKey: "nav.subsidyReceivable", icon: Landmark },
      { to: "/tally-export", labelKey: "nav.tallyExport", icon: Download },
      { to: "/reports", labelKey: "nav.reports", icon: FileBarChart },
      { to: "/unit-converter", labelKey: "nav.unitConverter", icon: Calculator },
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
  // A water droplet on a rounded-square tile -- matches the app's own
  // Android launcher icon and favicon (icon style, not its brand name:
  // this project keeps its own application identity throughout, per
  // README.md's "original branding rather than the reference product's
  // own branding" rule -- see branding.ts for the app's name/subtitle).
  return (
    <div className="pk-brand-tile">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 2.5c4.2 5.6 8 10.6 8 15a8 8 0 1 1-16 0c0-4.4 3.8-9.4 8-15Z" fill="#fff" />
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
          <div className="title">{APP_NAME}</div>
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
            <LayoutDashboard size={16} />
          </span>
          <span className="pk-nav-label">{t("nav.dashboard")}</span>
        </NavLink>

        {GROUPS.map((group) => {
          const isOpen = expanded.has(group.key);
          const isGroupActive = group.key === activeGroupKey;
          const GroupIcon = group.icon;
          return (
            <div className="pk-nav-group" key={group.key}>
              <button
                type="button"
                className={"pk-nav-group-header" + (isGroupActive ? " active" : "")}
                onClick={() => {
                  // In the collapsed (icon-rail) state, there's no room to
                  // show an expanded group inline -- re-expand the whole
                  // sidebar first so clicking a group icon always leads
                  // somewhere, instead of silently doing nothing.
                  if (document.body.classList.contains("pk-sidebar-collapsed")) {
                    document.body.classList.remove("pk-sidebar-collapsed");
                  }
                  toggle(group.key);
                }}
                aria-expanded={isOpen}
                title={t(group.labelKey)}
              >
                <span className="pk-nav-icon" aria-hidden="true">
                  <GroupIcon size={16} />
                </span>
                <span className="pk-nav-group-label">{t(group.labelKey)}</span>
                <span className={"pk-nav-chevron" + (isOpen ? " open" : "")} aria-hidden="true">
                  ▸
                </span>
              </button>
              {isOpen && (
                <div className="pk-nav-group-children">
                  {group.items.map((item) => {
                    const ItemIcon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        className={({ isActive }) => "pk-nav-link pk-nav-link-child" + (isActive ? " active" : "")}
                        onClick={closeDrawerOnMobile}
                      >
                        <span className="pk-nav-icon" aria-hidden="true">
                          <ItemIcon size={15} />
                        </span>
                        <span className="pk-nav-label">{t(item.labelKey)}</span>
                      </NavLink>
                    );
                  })}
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
            <RefreshCw size={16} />
          </span>
          <span className="pk-nav-label">{t("nav.syncStatus")}</span>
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
            <Settings size={16} />
          </span>
          <span className="pk-nav-label">{t("nav.settings")}</span>
        </NavLink>
      </div>
    </nav>
  );
}
