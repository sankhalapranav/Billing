import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, KeyRound, LogOut, Settings as SettingsIcon, User, Building2 } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useBusiness } from "../business/BusinessContext";
import { cacheBusted } from "../lib/imageCache";

type SettingsBranding = { shop_name?: string; logo_path?: string | null };

// The avatar/company chip in the top-right of the header, and the menu
// it opens -- replaces the old standalone Logout button (TopBar.tsx used
// to render one directly in the user chip) per the branding brief's
// "put Logout inside the profile dropdown" requirement.
export function ProfileDropdown() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout, photoVersion } = useAuth();
  const { activeBusiness } = useBusiness();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  // Shared with Settings.tsx / SetupBanner.tsx's own ["settings"] query --
  // reads whatever either of those last saved/invalidated, rather than a
  // second, independently-stale copy of the same data.
  const settingsQuery = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<SettingsBranding>("/api/settings"),
    staleTime: 60_000,
  });
  const companyName = settingsQuery.data?.shop_name || activeBusiness?.name || "";
  const hasCompanyLogo = !!settingsQuery.data?.logo_path;

  useEffect(() => {
    if (!open) return;
    function onPointerDown(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) setOpen(false);
    }
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  // Navigating away (a menu item's own Link-like click, or any other
  // route change) should never leave a stale open menu floating over
  // the next page.
  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  if (!user) return null;

  function go(path: string) {
    setOpen(false);
    navigate(path);
  }

  async function doLogout() {
    setOpen(false);
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="pk-profile-menu" ref={containerRef}>
      <button
        type="button"
        className="pk-profile-trigger"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {user.photo_path ? (
          <img className="pk-user-avatar-img" src={cacheBusted(api.printUrl("/api/auth/me/photo"), photoVersion)} alt="" />
        ) : (
          <span className="pk-user-avatar" aria-hidden="true">
            {user.name.trim().charAt(0).toUpperCase() || "?"}
          </span>
        )}
        <span className="pk-profile-trigger-text">
          <span className="pk-user-name">{user.name}</span>
          {companyName && <span className="pk-profile-company">{companyName}</span>}
        </span>
        {hasCompanyLogo && (
          <img
            className="pk-profile-company-logo"
            src={cacheBusted(api.printUrl("/api/settings/logo"), settingsQuery.dataUpdatedAt)}
            alt=""
          />
        )}
        <ChevronDown size={14} className="pk-profile-chevron" aria-hidden="true" />
      </button>

      {open && (
        <div className="pk-profile-panel" role="menu">
          <div className="pk-profile-panel-header">
            <div className="pk-profile-panel-name">{user.name}</div>
            <div className="pk-profile-panel-role">{activeBusiness?.role || user.role}</div>
          </div>
          <button type="button" role="menuitem" className="pk-profile-item" onClick={() => go("/my-profile")}>
            <User size={15} /> My Profile
          </button>
          <button type="button" role="menuitem" className="pk-profile-item" onClick={() => go("/company-profile")}>
            <Building2 size={15} /> Company Profile
          </button>
          <button type="button" role="menuitem" className="pk-profile-item" onClick={() => go("/settings")}>
            <SettingsIcon size={15} /> Settings
          </button>
          <button
            type="button"
            role="menuitem"
            className="pk-profile-item"
            onClick={() => go("/my-profile#change-password")}
          >
            <KeyRound size={15} /> Change Password
          </button>
          <div className="pk-profile-divider" />
          <button type="button" role="menuitem" className="pk-profile-item danger" onClick={doLogout}>
            <LogOut size={15} /> Logout
          </button>
        </div>
      )}
    </div>
  );
}
