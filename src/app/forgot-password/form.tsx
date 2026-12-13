"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import OtpInput from "@/components/auth/otp-input";
import { api } from "@/lib/api";

interface MessageResponse {
  message: string;
}

export default function ForgotPasswordForm({ initialEmail }: { initialEmail: string }) {
  const [email, setEmail] = useState(initialEmail);
  const [otp, setOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [hasRequestedCode, setHasRequestedCode] = useState(false);
  const [resendSeconds, setResendSeconds] = useState(60);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [complete, setComplete] = useState(false);

  useEffect(() => {
    if (resendSeconds <= 0) return;
    const timer = window.setTimeout(() => setResendSeconds((seconds) => seconds - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [resendSeconds]);

  async function requestCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await api.post<MessageResponse>("/auth/forgot-password", { email });
      setHasRequestedCode(true);
      setResendSeconds(60);
      setSuccess("If an account matches this address, a reset code is on its way.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not request a reset code.");
    } finally {
      setBusy(false);
    }
  }

  async function resetPassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const result = await api.post<MessageResponse>("/auth/reset-password", {
        email,
        otp,
        new_password: newPassword,
      });
      setComplete(true);
      setSuccess(result.message);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not reset the password.");
    } finally {
      setBusy(false);
    }
  }

  async function resendCode() {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await api.post<MessageResponse>("/auth/forgot-password", { email });
      setOtp("");
      setResendSeconds(60);
      setSuccess("If an account matches this address, a new reset code is on its way.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not resend the code.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <Link href="/" className="workspace-brand auth-brand">
        <span className="workspace-brand-mark">D</span>
        <span>DevFlow <span className="brand-muted">AI</span></span>
      </Link>
      <section className="auth-card">
        <p className="eyebrow">ACCOUNT RECOVERY</p>
        <h1>{complete ? "Password updated" : "Reset your password"}</h1>
        <p className="muted">
          {hasRequestedCode
            ? <>Enter the code sent to <strong>{email}</strong> and choose a new password.</>
            : "We’ll send a one-time code to the email address associated with your account."}
        </p>
        {complete ? (
          <div className="form-stack">
            <p className="notice notice-success" role="status">{success}</p>
            <Link className="button button-primary button-wide" href="/login">
              Back to sign in
            </Link>
          </div>
        ) : !hasRequestedCode ? (
          <form className="form-stack" onSubmit={(event) => void requestCode(event)}>
            <label>
              Email
              <input
                autoComplete="email"
                required
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </label>
            {error && <p className="notice notice-error" role="alert">{error}</p>}
            {success && <p className="notice notice-success" role="status">{success}</p>}
            <button className="button button-primary button-wide" disabled={busy}>
              {busy ? "Sending…" : "Send reset code"}
            </button>
          </form>
        ) : (
          <form className="form-stack" onSubmit={(event) => void resetPassword(event)}>
            <OtpInput value={otp} onChange={setOtp} disabled={busy} />
            <label>
              New password
              <input
                autoComplete="new-password"
                required
                minLength={8}
                maxLength={128}
                type="password"
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
              />
              <span className="field-hint">Use at least 8 characters.</span>
            </label>
            {error && <p className="notice notice-error" role="alert">{error}</p>}
            {success && <p className="notice notice-success" role="status">{success}</p>}
            <button className="button button-primary button-wide" disabled={busy || otp.length !== 6}>
              {busy ? "Updating…" : "Set new password"}
            </button>
            <button
              className="button button-secondary button-wide"
              disabled={busy || resendSeconds > 0}
              onClick={() => void resendCode()}
              type="button"
            >
              {resendSeconds > 0 ? `Resend code in ${resendSeconds}s` : "Resend code"}
            </button>
          </form>
        )}
        <p className="auth-footnote">
          Reset codes expire after five minutes and can only be used once.
        </p>
      </section>
    </main>
  );
}
