import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

interface UnitDef {
  key: string;
  labelKey: string;
  // multiplier to convert 1 of this unit into the category's base unit
  toBase: number;
}

interface Category {
  key: string;
  labelKey: string;
  units: UnitDef[];
}

// Base units chosen for irrigation-shop use (area in sq. metre, length
// in metre, flow in litres/hour, pressure in bar, volume in litre) --
// matches the reference app's own calculator screen, a flat list of
// conversion categories rather than a generic unit-conversion library.
const CATEGORIES: Category[] = [
  {
    key: "area",
    labelKey: "unitConverter.area",
    units: [
      { key: "ha", labelKey: "unitConverter.hectare", toBase: 10000 },
      { key: "acre", labelKey: "unitConverter.acre", toBase: 4046.8564224 },
      { key: "guntha", labelKey: "unitConverter.guntha", toBase: 101.17 },
      { key: "sqm", labelKey: "unitConverter.sqMeter", toBase: 1 },
      { key: "sqft", labelKey: "unitConverter.sqFeet", toBase: 0.09290304 },
    ],
  },
  {
    key: "length",
    labelKey: "unitConverter.length",
    units: [
      { key: "m", labelKey: "unitConverter.meter", toBase: 1 },
      { key: "ft", labelKey: "unitConverter.feet", toBase: 0.3048 },
      { key: "inch", labelKey: "unitConverter.inch", toBase: 0.0254 },
      { key: "km", labelKey: "unitConverter.km", toBase: 1000 },
    ],
  },
  {
    key: "flow",
    labelKey: "unitConverter.flow",
    units: [
      { key: "lph", labelKey: "unitConverter.lph", toBase: 1 },
      { key: "lpm", labelKey: "unitConverter.lpm", toBase: 60 },
      { key: "lps", labelKey: "unitConverter.lps", toBase: 3600 },
    ],
  },
  {
    key: "pressure",
    labelKey: "unitConverter.pressure",
    units: [
      { key: "bar", labelKey: "unitConverter.bar", toBase: 1 },
      { key: "psi", labelKey: "unitConverter.psi", toBase: 0.0689476 },
      { key: "kgcm2", labelKey: "unitConverter.kgcm2", toBase: 0.980665 },
    ],
  },
  {
    key: "volume",
    labelKey: "unitConverter.volume",
    units: [
      { key: "liter", labelKey: "unitConverter.liter", toBase: 1 },
      { key: "cubicm", labelKey: "unitConverter.cubicMeter", toBase: 1000 },
      { key: "gallon", labelKey: "unitConverter.gallon", toBase: 3.78541 },
    ],
  },
];

export default function UnitConverter() {
  const { t } = useTranslation();
  const [categoryKey, setCategoryKey] = useState(CATEGORIES[0].key);
  const category = CATEGORIES.find((c) => c.key === categoryKey) || CATEGORIES[0];
  const [fromUnit, setFromUnit] = useState(category.units[0].key);
  const [toUnit, setToUnit] = useState(category.units[1].key);
  const [value, setValue] = useState("1");

  function selectCategory(key: string) {
    const cat = CATEGORIES.find((c) => c.key === key) || CATEGORIES[0];
    setCategoryKey(key);
    setFromUnit(cat.units[0].key);
    setToUnit(cat.units[1]?.key || cat.units[0].key);
  }

  const result = useMemo(() => {
    const from = category.units.find((u) => u.key === fromUnit);
    const to = category.units.find((u) => u.key === toUnit);
    const n = parseFloat(value);
    if (!from || !to || Number.isNaN(n)) return null;
    return (n * from.toBase) / to.toBase;
  }, [category, fromUnit, toUnit, value]);

  return (
    <div>
      <div className="pk-page-header">
        <h1>{t("nav.unitConverter")}</h1>
      </div>

      <div className="pk-card">
        <div className="pk-filter-tabs">
          {CATEGORIES.map((c) => (
            <button
              key={c.key}
              type="button"
              className={"pk-filter-tab" + (categoryKey === c.key ? " active" : "")}
              onClick={() => selectCategory(c.key)}
            >
              {t(c.labelKey)}
            </button>
          ))}
        </div>
      </div>

      <div className="pk-card">
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>{t("unitConverter.value")}</label>
            <input type="number" value={value} onChange={(e) => setValue(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>{t("unitConverter.from")}</label>
            <select value={fromUnit} onChange={(e) => setFromUnit(e.target.value)}>
              {category.units.map((u) => (
                <option key={u.key} value={u.key}>
                  {t(u.labelKey)}
                </option>
              ))}
            </select>
          </div>
          <div className="pk-field">
            <label>{t("unitConverter.to")}</label>
            <select value={toUnit} onChange={(e) => setToUnit(e.target.value)}>
              {category.units.map((u) => (
                <option key={u.key} value={u.key}>
                  {t(u.labelKey)}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="pk-stat-card" style={{ marginTop: 16, maxWidth: 320 }}>
          <div className="pk-stat-label">{t("unitConverter.result")}</div>
          <div className="pk-stat-value">
            {result == null
              ? "-"
              : `${result.toLocaleString("en-IN", { maximumFractionDigits: 6 })} ${t(
                  category.units.find((u) => u.key === toUnit)?.labelKey || ""
                )}`}
          </div>
        </div>
      </div>
    </div>
  );
}
