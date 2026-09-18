import { useEffect, useState } from "react";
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
  emptyHint,
}: {
  label: string;
  onAdd: (nameEn: string, nameMr: string) => Promise<void>;
  disabled?: boolean;
  // Shown above the "+ Add" control, and the add form opens by itself,
  // when the parent already knows the dropdown above it came back empty
  // -- an empty <select> with a small link below it reads as "broken",
  // not "add one here", unless that's spelled out and put front and
  // center instead of tucked behind a click.
  emptyHint?: string;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(!!emptyHint);
  const [nameEn, setNameEn] = useState("");
  const [nameMr, setNameMr] = useState("");
  const [saving, setSaving] = useState(false);

  // emptyHint often isn't known yet at the very first render after the
  // parent (district/taluka) selection changes -- the list query hasn't
  // resolved as empty yet at that instant, so the `useState` initial
  // value above can miss it. Catching it here too, once the query
  // actually comes back empty, means it doesn't depend on that race.
  useEffect(() => {
    if (emptyHint) setOpen(true);
  }, [emptyHint]);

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
    <div style={{ marginTop: 4 }}>
      {emptyHint && (
        <div style={{ fontSize: 11.5, color: "var(--pk-text-muted)", marginBottom: 3 }}>{emptyHint}</div>
      )}
      <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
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
    </div>
  );
}
