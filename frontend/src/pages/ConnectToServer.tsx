import { useState } from "react";
import { setServerBaseUrl } from "../api/serverConfig";

function normalize(input: string): string {
  let v = input.trim();
  if (!v) return v;
  if (!/^https?:\/\//i.test(v)) v = `http://${v}`;
  return v.replace(/\/+$/, "");
}

// Shown only on the Android app (see App.tsx's native-platform gate),
// before Login, whenever no shop-PC address has been saved yet --
// equivalent to the desktop build's "it just works on 127.0.0.1", which
// has no meaning for a phone that's a completely separate device on the
// shop's WiFi.
export default function ConnectToServer({ onConnected }: { onConnected: () => void }) {
  const [address, setAddress] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function testAndSave(e: React.FormEvent) {
    e.preventDefault();
    const url = normalize(address);
    if (!url) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${url}/api/health`);
      if (!res.ok) throw new Error();
      setServerBaseUrl(url);
      onConnected();
    } catch {
      setError(
        "Couldn't reach that address. Make sure your phone is on the same WiFi as the shop computer, and that Pushkar Irrigation is open there."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 20,
        background:
          "radial-gradient(1100px 620px at 85% -10%, rgba(67, 56, 202, 0.14), transparent 55%)," +
          "radial-gradient(900px 520px at -10% 110%, rgba(37, 99, 235, 0.12), transparent 55%)," +
          "linear-gradient(180deg, #eef1f7 0%, #e8ecf5 100%)",
      }}
    >
      <form
        onSubmit={testAndSave}
        className="pk-card"
        style={{ width: 380, padding: "34px 32px", boxShadow: "var(--pk-shadow-lg)" }}
      >
        <div style={{ textAlign: "center", marginBottom: 20 }}>
          <svg width="52" height="52" viewBox="0 0 34 34" fill="none" style={{ margin: "0 auto 12px" }}>
            <defs>
              <linearGradient id="pk-connect-grad" x1="0" y1="0" x2="34" y2="34" gradientUnits="userSpaceOnUse">
                <stop offset="0" stopColor="#6366f1" />
                <stop offset="1" stopColor="#2563eb" />
              </linearGradient>
            </defs>
            <circle cx="17" cy="17" r="17" fill="url(#pk-connect-grad)" />
            <path d="M17 6.5c3.6 4.9 7 9.3 7 13.2a7 7 0 1 1-14 0c0-3.9 3.4-8.3 7-13.2Z" fill="#fff" fillOpacity="0.95" />
          </svg>
          <div style={{ fontSize: 19, fontWeight: 800, letterSpacing: "-0.015em" }}>Connect to Your Shop Computer</div>
          <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginTop: 8, lineHeight: 1.5 }}>
            On the shop computer, open Pushkar Irrigation, go to <b>Settings</b>, and look under{" "}
            <b>Phone App</b> for the address to enter below.
          </div>
        </div>

        {error && (
          <div className="pk-checklist-item" style={{ background: "#fdeaea", color: "#a83a3a", marginBottom: 10 }}>
            {error}
          </div>
        )}

        <div className="pk-field">
          <label>Shop Computer Address</label>
          <input
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="192.168.1.50:8000"
            autoFocus
            autoCapitalize="none"
            autoCorrect="off"
          />
        </div>

        <button className="pk-btn" type="submit" disabled={busy || !address.trim()} style={{ marginTop: 16, width: "100%" }}>
          {busy ? "Checking..." : "Connect"}
        </button>

        <div style={{ fontSize: 11, color: "var(--pk-text-muted)", marginTop: 14, textAlign: "center" }}>
          Your phone and the shop computer need to be on the same WiFi network.
        </div>
      </form>
    </div>
  );
}
