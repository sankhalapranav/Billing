import { useState } from "react";
import { useTranslation } from "react-i18next";

// The seeded location master only covers a starter subset of Maharashtra's
// talukas/villages (see backend/app/seed.py's own docstring) -- this lets
// whoever is actually filing a farmer add the one real taluka/village
// their farmer is in, right here, rather than being blocked on a static
// list that can never realistically be complete (~358 talukas, 40,000+
// villages). Saved once, it shows up in the dropdown for every filing
// after that.
export function AddLocationInline({
  label,
  onAdd,
  disabled,
}: {
  label: string;
  onAdd: (nameEn: string, nameMr: string) => Promise<void>;
  disabled?: boolean;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [nameEn, setNameEn] = useState("");
  const [nameMr, setNameMr] = useState("");
  const [saving, setSaving] = useState(false);

  if (!open) {
    return (
      <button
        type="button"
        className="pk-link-btn"
        disabled={disabled}
        onClick={() => setOpen(true)}
        style={{ fontSize: 12, marginTop: 4 }}
      >
        {label}
      </button>
    );
  }

  async function save() {
    if (!nameEn.trim() || !nameMr.trim()) return;
    setSaving(true);
    try {
      await onAdd(nameEn.trim(), nameMr.trim());
      setNameEn("");
      setNameMr("");
      setOpen(false);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={{ display: "flex", gap: 6, marginTop: 4, alignItems: "center" }}>
      <input
        placeholder={t("farmer.newNameEn")}
        value={nameEn}
        onChange={(e) => setNameEn(e.target.value)}
        style={{ maxWidth: 140 }}
      />
      <input
        placeholder={t("farmer.newNameMr")}
        value={nameMr}
        onChange={(e) => setNameMr(e.target.value)}
        style={{ maxWidth: 140 }}
      />
      <button type="button" className="pk-btn-small" disabled={saving} onClick={save}>
        {t("farmer.addAndUse")}
      </button>
      <button type="button" className="pk-link-btn" onClick={() => setOpen(false)}>
        {t("farmer.cancel")}
      </button>
    </div>
  );
}
