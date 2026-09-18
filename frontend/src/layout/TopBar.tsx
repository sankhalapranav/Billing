import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { useState } from "react";
import { useAuth } from "../auth/AuthContext";

export function TopBar() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [query, setQuery] = useState("");

  function onSearch(e: React.FormEvent) {
    e.preventDefault();
    if (query.trim()) navigate(`/search?q=${encodeURIComponent(query.trim())}`);
  }

  return (
    <header className="pk-topbar">
      <form onSubmit={onSearch} style={{ flex: 1, display: "flex" }}>
        <input
          className="pk-search"
          placeholder={t("common.search") + "..."}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </form>
      <div className="pk-lang-switch">
        <button className={i18n.language === "en" ? "active" : ""} onClick={() => i18n.changeLanguage("en")}>
          {t("language.english")}
        </button>
        <button className={i18n.language === "mr" ? "active" : ""} onClick={() => i18n.changeLanguage("mr")}>
          {t("language.marathi")}
        </button>
      </div>
      {user && (
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginLeft: 14 }}>
          <span style={{ fontSize: 12.5, color: "var(--pk-text-muted)" }}>{user.name}</span>
          <button
            className="pk-btn secondary"
            type="button"
            onClick={async () => {
              await logout();
              navigate("/login", { replace: true });
            }}
          >
            Logout
          </button>
        </div>
      )}
    </header>
  );
}
