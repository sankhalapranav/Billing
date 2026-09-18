import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api/client";

// Settings.shop_name is seeded blank on purpose (this app ships to other
// dealers, not just the one it was originally built for -- see
// backend/app/seed.py's own docstring) -- every fresh install needs the
// new owner to set their own shop details before the papers/invoices this
// app prints are actually usable. This nudges them there once, from
// anywhere in the app, until they do.
export function SetupBanner() {
  const { t } = useTranslation();
  const location = useLocation();
  const settings = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<{ shop_name: string }>("/api/settings"),
  });

  if (!settings.data || settings.data.shop_name?.trim() || location.pathname === "/settings") {
    return null;
  }

  return (
    <div className="pk-setup-banner">
      <span>{t("setup.bannerText")}</span>
      <Link to="/settings" className="pk-btn-small">
        {t("setup.bannerAction")}
      </Link>
    </div>
  );
}
