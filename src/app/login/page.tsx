"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import OtpInput from "@/components/auth/otp-input";
import { ApiError, api } from "@/lib/api";
import type { User } from "@/lib/types";

interface AuthResponse {
  user: User;
}

interface LoginChallengeResponse {
  challenge_id: string;
  expires_in_seconds: number;
  resend_after_seconds: number;
}

interface LoginChallengeStatusResponse {
  status: "pending" | "sent" | "failed" | "expired";
}

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [challengeId, setChallengeId] = useState("");
  const [otp, setOtp] = useState("");
  const [resendSeconds, setResendSeconds] = useState(0);
  const [deliveryStatus, setDeliveryStatus] =
    useState<LoginChallengeStatusResponse["status"]>("pending");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!challengeId || deliveryStatus !== "pending") return;
    let active = true;
    let timeout: number | undefined;

    async function checkDelivery() {
      try {
        const status = await api.get<LoginChallengeStatusResponse>(
          `/auth/login/challenges/${encodeURIComponent(challengeId)}`,
        );
        if (!active) return;
        if (status.status === "pending") {
          timeout = window.setTimeout(() => void checkDelivery(), 1000);
          return;
        }
        setDeliveryStatus(status.status);
        if (status.status === "sent") {
          setSuccess("Your sign-in code is on its way. Check your inbox.");
        } else if (status.status === "failed") {
          setResendSeconds(0);
          setError("We couldn’t send your sign-in code. Please try resending it.");
        } else if (status.status === "expired") {
          setResendSeconds(0);
          setError("This sign-in code expired. Please request a new one.");
        }
      } catch (requestError) {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : "Could not check sign-in code delivery.",
          );
          timeout = window.setTimeout(() => void checkDelivery(), 2000);
        }
      }
    }

    timeout = window.setTimeout(() => void checkDelivery(), 1000);
    return () => {
      active = false;
      if (timeout !== undefined) window.clearTimeout(timeout);
    };
  }, [challengeId, deliveryStatus]);

  useEffect(() => {
    if (resendSeconds <= 0) return;
    const timer = window.setTimeout(() => setResendSeconds((seconds) => seconds - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [resendSeconds]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setBusy(true);
    try {
      if (mode === "register") {
        await api.post<AuthResponse>("/auth/register", { name, email, password });
        setMode("login");
        setPassword("");
        setSuccess("Account created. Sign in to receive a one-time code.");
        return;
      }

      const challenge = await api.post<LoginChallengeResponse>("/auth/login", {
        email,
        password,
      });
      setChallengeId(challenge.challenge_id);
      setOtp("");
      setDeliveryStatus("pending");
      setResendSeconds(challenge.resend_after_seconds);
      setPassword("");
      setSuccess("We’re preparing your sign-in code.");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : mode === "login"
            ? "Could not sign in. Please try again."
            : "Could not create your account. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function verifyOtp(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await api.post<AuthResponse>("/auth/login/verify-otp", {
        challenge_id: challengeId,
        otp,
      });
      router.replace("/dashboard");
    } catch (requestError) {
      if (requestError instanceof ApiError && requestError.status === 409) {
        setSuccess(requestError.message);
      } else {
        setError(
          requestError instanceof Error
            ? requestError.message
            : "Could not verify the code. Please try again.",
        );
      }
    } finally {
      setBusy(false);
    }
  }

  async function resendOtp() {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const challenge = await api.post<LoginChallengeResponse>("/auth/login/resend-otp", {
        challenge_id: challengeId,
      });
      setChallengeId(challenge.challenge_id);
      setOtp("");
      setDeliveryStatus("pending");
      setResendSeconds(challenge.resend_after_seconds);
      setSuccess("A new sign-in code is being sent.");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not resend your sign-in code.",
      );
    } finally {
      setBusy(false);
    }
  }

  function backToLogin() {
    setChallengeId("");
    setOtp("");
    setResendSeconds(0);
    setDeliveryStatus("pending");
    setError("");
    setSuccess("");
  }

  return (
    <main className="auth-page">
      <Link href="/" className="workspace-brand auth-brand">
        <span className="workspace-brand-mark">D</span>
        <span>DevFlow <span className="brand-muted">AI</span></span>
      </Link>
      <section className="auth-card">
        {challengeId ? (
          <>
            <p className="eyebrow">SECURE SIGN IN</p>
            <h1>Check your email</h1>
            <p className="muted">
              Enter the six-digit sign-in code sent to <strong>{email}</strong>.
            </p>
            <form className="form-stack" onSubmit={(event) => void verifyOtp(event)}>
              <OtpInput value={otp} onChange={setOtp} disabled={busy} />
              {error && <p className="notice notice-error" role="alert">{error}</p>}
              {success && <p className="notice notice-success" role="status">{success}</p>}
              <button
                className="button button-primary button-wide"
                disabled={busy || otp.length !== 6}
              >
                {busy ? "Verifying…" : "Verify and sign in"}
              </button>
              <button
                className="button button-secondary button-wide"
                disabled={busy || resendSeconds > 0}
                onClick={() => void resendOtp()}
                type="button"
              >
                {resendSeconds > 0 ? `Resend code in ${resendSeconds}s` : "Resend code"}
              </button>
              <button className="button button-quiet" onClick={backToLogin} type="button">
                Back to Login
              </button>
            </form>
            <p className="auth-footnote">
              The code expires in five minutes and can only be used once.
            </p>
          </>
        ) : (
          <>
            <p className="eyebrow">YOUR AI WORKSPACE</p>
            <h1>{mode === "login" ? "Welcome back" : "Create your account"}</h1>
            <p className="muted">
              {mode === "login"
                ? "Sign in to pick up where your team left off."
                : "Start organizing projects, workflows, and AI-assisted work."}
            </p>
            <div className="auth-mode-switch" role="group" aria-label="Account action">
              <button
                type="button"
                className={mode === "login" ? "auth-mode-active" : ""}
                onClick={() => {
                  setMode("login");
                  setError("");
                  setSuccess("");
                }}
              >
                Sign in
              </button>
              <button
                type="button"
                className={mode === "register" ? "auth-mode-active" : ""}
                onClick={() => {
                  setMode("register");
                  setError("");
                  setSuccess("");
                }}
              >
                Create account
              </button>
            </div>
            <form className="form-stack" onSubmit={(event) => void submit(event)}>
              {mode === "register" && (
                <label>
                  Name
                  <input
                    autoComplete="name"
                    required
                    maxLength={120}
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                </label>
              )}
              <label>
                Email
                <input
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                />
              </label>
              <label>
                Password
                <input
                  type="password"
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  required
                  minLength={mode === "login" ? 1 : 8}
                  maxLength={128}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                />
                {mode === "register" && (
                  <span className="field-hint">Use at least 8 characters.</span>
                )}
              </label>
              {error && <p className="notice notice-error" role="alert">{error}</p>}
              {success && <p className="notice notice-success" role="status">{success}</p>}
              {mode === "login" && (
                <Link
                  className="text-link"
                  href={`/forgot-password?email=${encodeURIComponent(email.trim())}`}
                >
                  Forgot password?
                </Link>
              )}
              <button className="button button-primary button-wide" disabled={busy}>
                {busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}
              </button>
            </form>
            <p className="auth-footnote">
              By continuing, you agree to use your workspace responsibly and keep project data private.
            </p>
          </>
        )}
      </section>
    </main>
  );
}
