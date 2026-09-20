import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";

// Settings.shop_name is seeded blank on purpose (this app ships to other
// dealers, not just the one it was originally built for -- see
// backend/app/seed.py's own docstring) -- every fresh install needs the
// new owner to set their own shop details before the papers/invoices this
// app prints are actually usable. This nudges them there once, from
// anywhere in the app, until they do.
//
// Separately, the seeded starter account's password ("admin123") is
// public -- it's sitting in this project's own README, on a public repo
// -- so a signed-in user still using it gets the same kind of persistent
// nudge (backend/app/services/auth.py::has_default_password, surfaced on
// every login/register/me response) until they change it via the
// Account section already on this same page.
export function SetupBanner() {
  const { t } = useTranslation();
  const location = useLocation();
  const { user } = useAuth();
  const settings = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<{ shop_name: string }>("/api/settings"),
  });

  if (location.pathname === "/settings") return null;

  const needsShopDetails = !!settings.data && !settings.data.shop_name?.trim();
  const needsPasswordChange = !!user?.has_default_password;
  if (!needsShopDetails && !needsPasswordChange) return null;

  return (
    <div className="pk-setup-banner">
      <span>{needsShopDetails ? t("setup.bannerText") : t("setup.passwordBannerText")}</span>
      <Link to="/settings" className="pk-btn-small">
        {t("setup.bannerAction")}
      </Link>
    </div>
  );
}
