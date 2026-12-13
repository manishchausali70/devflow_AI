"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import OtpInput from "@/components/auth/otp-input";
import { api } from "@/lib/api";

interface MessageResponse {
  message: string;
}

export default function VerifyEmailForm({ initialEmail }: { initialEmail: string }) {
  const [email, setEmail] = useState(initialEmail);
  const [otp, setOtp] = useState("");
  const [hasCode, setHasCode] = useState(initialEmail.length > 0);
  const [resendSeconds, setResendSeconds] = useState(60);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [verified, setVerified] = useState(false);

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
      await api.post<MessageResponse>("/auth/send-otp", { email });
      setHasCode(true);
      setResendSeconds(60);
      setVerified(false);
      setSuccess("If this address is eligible, a verification code is on its way.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not send a code.");
    } finally {
      setBusy(false);
    }
  }

  async function verifyCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const result = await api.post<MessageResponse>("/auth/verify-otp", { email, otp });
      setSuccess(result.message);
      setVerified(true);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not verify the code.");
    } finally {
      setBusy(false);
    }
  }

  async function resendCode() {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await api.post<MessageResponse>("/auth/resend-otp", { email });
      setOtp("");
      setResendSeconds(60);
      setVerified(false);
      setSuccess("If this address is eligible, a new verification code is on its way.");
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
        <p className="eyebrow">SECURE YOUR WORKSPACE</p>
        <h1>Verify your email</h1>
        <p className="muted">
          {hasCode
            ? <>Enter the six-digit code sent to <strong>{email}</strong>.</>
            : "Enter your account email and we’ll send you a verification code."}
        </p>
        {!hasCode ? (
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
              {busy ? "Sending…" : "Send verification code"}
            </button>
          </form>
        ) : verified ? (
          <div className="form-stack">
            <p className="notice notice-success" role="status">{success}</p>
            <Link className="button button-primary button-wide" href="/login">
              Continue to sign in
            </Link>
          </div>
        ) : (
          <form className="form-stack" onSubmit={(event) => void verifyCode(event)}>
            <OtpInput value={otp} onChange={setOtp} disabled={busy} />
            {error && <p className="notice notice-error" role="alert">{error}</p>}
            {success && <p className="notice notice-success" role="status">{success}</p>}
            <button
              className="button button-primary button-wide"
              disabled={busy || otp.length !== 6}
            >
              {busy ? "Verifying…" : "Verify email"}
            </button>
            <button
              className="button button-secondary button-wide"
              disabled={busy || resendSeconds > 0}
              onClick={() => void resendCode()}
              type="button"
            >
              {resendSeconds > 0 ? `Resend code in ${resendSeconds}s` : "Resend code"}
            </button>
            <button
              className="button button-quiet"
              onClick={() => {
                setHasCode(false);
                setOtp("");
                setError("");
                setSuccess("");
                setVerified(false);
              }}
              type="button"
            >
              Use a different email
            </button>
          </form>
        )}
        {!verified && (
          <p className="auth-footnote">
            Codes expire after five minutes. Check your spam folder if the email does not arrive.
          </p>
        )}
      </section>
    </main>
  );
}
