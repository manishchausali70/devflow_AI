"use client";

import { useEffect, useState, type FormEvent } from "react";
import AppShell from "@/components/workspace/app-shell";
import { api } from "@/lib/api";
import type { User } from "@/lib/types";

export default function SettingsPage() {
  const [user, setUser] = useState<User | null>(null);
  const [name, setName] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get<User>("/auth/me")
      .then((profile) => {
        setUser(profile);
        setName(profile.name);
      })
      .catch((requestError: unknown) => setError(requestError instanceof Error ? requestError.message : "Could not load profile."));
  }, []);

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const updated = await api.patch<User>("/auth/me", { name });
      setUser(updated);
      setName(updated.name);
      setMessage("Profile updated.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not update profile.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="page-heading"><div><p className="eyebrow">PREFERENCES</p><h1>Settings</h1><p className="muted">Manage your profile and account details.</p></div></div>
      {error && <p className="notice notice-error" role="alert">{error}</p>}
      <section className="panel settings-panel">
        <div className="panel-heading"><div><p className="eyebrow">PROFILE</p><h2>Your account</h2></div></div>
        <form className="form-stack" onSubmit={(event) => void saveProfile(event)}>
          <label>Name<input required minLength={1} maxLength={120} value={name} onChange={(event) => setName(event.target.value)} /></label>
          <label>Email<input value={user?.email ?? ""} readOnly /></label>
          {message && <p className="notice notice-success" role="status">{message}</p>}
          <button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
        </form>
      </section>
    </AppShell>
  );
}
