import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";

type NamedRecord = { id: number; name: string };

// Generic "pick from a list, or add one right here" control. Backs both
// CompanyPicker (manufacturing companies) and SupplierPicker (Purchase
// suppliers) -- both hit the same wall on a fresh install: the list is
// empty, the only field the backend actually requires is `name`, and
// before this existed the only way to add one was to leave the page for
// Settings/Suppliers. See CompanyPicker's own history: that was exactly
// the "I can't add purchase stock" bug, and the same empty-list trap was
// still there for suppliers even after that fix, because AddBillForm's
// supplier dropdown draws from a separate, equally-unseeded list -- this
// generalizes the fix instead of copy-pasting it a second time.
export function PickerWithAdd({
  label,
  addLabel,
  namePlaceholder,
  emptyLabel,
  selectLabel,
  saveLabel,
  savingLabel,
  items,
  value,
  onChange,
  createUrl,
  queryKey,
}: {
  label: string;
  addLabel: string;
  namePlaceholder: string;
  emptyLabel: string;
  selectLabel: string;
  saveLabel: string;
  savingLabel: string;
  items: NamedRecord[];
  value: number | "";
  onChange: (id: number | "") => void;
  createUrl: string;
  queryKey: string;
}) {
  const qc = useQueryClient();
  const [showAdd, setShowAdd] = useState(items.length === 0);
  const [name, setName] = useState("");

  const addItem = useMutation({
    mutationFn: (name: string) => api.post<NamedRecord>(createUrl, { name }),
    onSuccess: (created) => {
      qc.invalidateQueries({ queryKey: [queryKey] });
      onChange(created.id);
      setName("");
      setShowAdd(false);
    },
  });

  return (
    <div className="pk-field">
      <label>{label}</label>
      <div style={{ display: "flex", gap: 6 }}>
        <select value={value} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : "")}>
          <option value="">{items.length ? selectLabel : emptyLabel}</option>
          {items.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <button className="pk-btn secondary" type="button" onClick={() => setShowAdd((v) => !v)}>
          {addLabel}
        </button>
      </div>
      {showAdd && (
        <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
          <input
            placeholder={namePlaceholder}
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && name.trim()) addItem.mutate(name.trim());
            }}
          />
          <button
            className="pk-btn"
            type="button"
            disabled={!name.trim() || addItem.isPending}
            onClick={() => addItem.mutate(name.trim())}
          >
            {addItem.isPending ? savingLabel : saveLabel}
          </button>
        </div>
      )}
      {addItem.isError && (
        <div style={{ color: "var(--pk-danger)", fontSize: 11.5, marginTop: 4 }}>{(addItem.error as Error).message}</div>
      )}
    </div>
  );
}
