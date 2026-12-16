import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { cacheBusted } from "../lib/imageCache";

// A focused view over the signed-in user's own account -- photo and
// password only. Name/username/role changes stay owner-only, via
// Settings -> Users (see app/routers/businesses.py), not duplicated
// here.
export default function MyProfile() {
  const { user, refresh, photoVersion } = useAuth();
  const [photoBusy, setPhotoBusy] = useState(false);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordMessage, setPasswordMessage] = useState<{ text: string; ok: boolean } | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);
  const passwordSectionRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (window.location.hash === "#change-password") {
      passwordSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, []);

  async function uploadPhoto(file: File) {
    setPhotoError(null);
    setPhotoBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const resp = await fetch(api.printUrl("/api/auth/me/photo"), { method: "POST", body: form, credentials: "include" });
      if (resp.ok) {
        await refresh();
      } else {
        const body = await resp.json().catch(() => null);
        setPhotoError(body?.detail || "Could not upload photo.");
      }
    } finally {
      setPhotoBusy(false);
    }
  }

  async function removePhoto() {
    setPhotoBusy(true);
    try {
      await api.delete("/api/auth/me/photo");
      await refresh();
    } finally {
      setPhotoBusy(false);
    }
  }

  async function changePassword() {
    setPasswordMessage(null);
    setChangingPassword(true);
    try {
      await api.put("/api/auth/change-password", { current_password: currentPassword, new_password: newPassword });
      setCurrentPassword("");
      setNewPassword("");
      setPasswordMessage({ text: "Password updated.", ok: true });
    } catch (e: any) {
      setPasswordMessage({ text: e.message || "Could not change password.", ok: false });
    } finally {
      setChangingPassword(false);
    }
  }

  if (!user) return null;

  return (
    <div>
      <div className="pk-card">
        <div className="pk-card-title">My Profile</div>
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          {user.photo_path ? (
            <img
              src={cacheBusted(api.printUrl("/api/auth/me/photo"), photoVersion)}
              alt="Your profile"
              style={{ width: 72, height: 72, borderRadius: "50%", objectFit: "cover", border: "1px solid var(--pk-border)" }}
            />
          ) : (
            <span
              style={{
                width: 72,
                height: 72,
                borderRadius: "50%",
                background: "var(--pk-teal)",
                color: "#fff",
                fontSize: 26,
                fontWeight: 650,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
              aria-hidden="true"
            >
              {user.name.trim().charAt(0).toUpperCase() || "?"}
            </span>
          )}
          <div>
            <div style={{ fontWeight: 650, fontSize: 15 }}>{user.name}</div>
            <div style={{ fontSize: 12.5, color: "var(--pk-text-muted)", marginBottom: 10 }}>
              {user.username} · {user.role}
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <label className="pk-btn secondary" style={{ cursor: "pointer" }}>
                {photoBusy ? "..." : "Upload photo"}
                <input
                  type="file"
                  accept=".png,.jpg,.jpeg,.svg"
                  style={{ display: "none" }}
                  disabled={photoBusy}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) uploadPhoto(file);
                    e.target.value = "";
                  }}
                />
              </label>
              {user.photo_path && (
                <button className="pk-btn secondary" type="button" onClick={removePhoto} disabled={photoBusy}>
                  Remove
                </button>
              )}
            </div>
            {photoError && <p style={{ color: "var(--pk-danger)", fontSize: 12, marginTop: 8 }}>{photoError}</p>}
          </div>
        </div>
      </div>

      <div className="pk-card" id="change-password" ref={passwordSectionRef}>
        <div className="pk-card-title">Change Password</div>
        <div className="pk-field-grid">
          <div className="pk-field">
            <label>Current Password</label>
            <input type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
          </div>
          <div className="pk-field">
            <label>New Password</label>
            <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
          </div>
        </div>
        {passwordMessage && (
          <p style={{ fontSize: 12.5, color: passwordMessage.ok ? "var(--pk-success)" : "var(--pk-danger)", marginBottom: 10 }}>
            {passwordMessage.text}
          </p>
        )}
        <button
          className="pk-btn"
          type="button"
          onClick={changePassword}
          disabled={changingPassword || !currentPassword || newPassword.length < 6}
        >
          {changingPassword ? "Saving..." : "Change Password"}
        </button>
      </div>
    </div>
  );
}
