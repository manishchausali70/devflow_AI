"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, ApiError } from "@/lib/api";
import type { User } from "@/lib/types";

const navigation = [
  { href: "/dashboard", label: "Workspace" },
  { href: "/runs", label: "Runs" },
  { href: "/agents", label: "AI agents" },
  { href: "/analytics", label: "Analytics" },
  { href: "/settings", label: "Settings" },
];

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api
      .get<User>("/auth/me")
      .then((currentUser) => {
        if (active) setUser(currentUser);
      })
      .catch((requestError: unknown) => {
        if (!active) return;
        if (requestError instanceof ApiError && requestError.status === 401) {
          router.replace("/login");
          return;
        }
        setError(
          requestError instanceof Error
            ? requestError.message
            : "Could not connect to the DevFlow API.",
        );
      });
    return () => {
      active = false;
    };
  }, [router]);

  async function logout() {
    try {
      await api.post<void>("/auth/logout");
      router.replace("/login");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not log out. Please try again.",
      );
    }
  }

  if (error) {
    return (
      <main className="workspace-gate">
        <section className="workspace-card">
          <h1>Can’t reach DevFlow</h1>
          <p>{error}</p>
          <p className="muted">
            Start the API with <code>uvicorn backend.app.main:app --reload --port 8000</code>.
          </p>
          <button className="button button-secondary" onClick={() => window.location.reload()}>
            Try again
          </button>
        </section>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="workspace-gate">
        <div className="loading-mark" aria-label="Loading workspace" />
      </main>
    );
  }

  return (
    <div className="workspace-shell">
      <header className="workspace-topbar">
        <Link href="/dashboard" className="workspace-brand">
          <span className="workspace-brand-mark">D</span>
          <span>DevFlow <span className="brand-muted">AI</span></span>
        </Link>
        <nav className="workspace-nav" aria-label="Workspace navigation">
          {navigation.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={pathname === item.href ? "workspace-nav-active" : ""}
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="workspace-user">
          <span className="workspace-user-name">{user.name}</span>
          <button className="button button-quiet" onClick={() => void logout()}>
            Log out
          </button>
        </div>
      </header>
      <main className="workspace-main">{children}</main>
    </div>
  );
}
