"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";
import { ApiError, apiRequest, MeResponse, ADMIN_SESSION_KEY } from "../../../lib/admin-api";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const result = await apiRequest<{ access_token: string; token_type: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      const identity = await apiRequest<MeResponse>(
        "/auth/me",
        {},
        result.access_token,
      );
      if (!identity.is_platform_admin) {
        setError("This account does not have Platform Admin access.");
        return;
      }
      window.sessionStorage.setItem(ADMIN_SESSION_KEY, result.access_token);
      router.replace("/admin");
    } catch (requestError) {
      if (requestError instanceof ApiError && requestError.status === 403) {
        setError("This account does not have Platform Admin access.");
      } else {
        setError(
          requestError instanceof ApiError && requestError.status === 401
            ? "Invalid email or password."
            : requestError instanceof Error
              ? requestError.message
              : "Sign in could not be completed. Try again.",
        );
      }
    } finally {
      setSubmitting(false);
    }
  }

  const reason = searchParams.get("reason");
  const notice =
    reason === "session"
      ? "Your session has expired. Sign in again to continue."
      : reason === "forbidden"
        ? "This account does not have Platform Admin access."
        : reason === "unavailable"
          ? "We could not verify your account. Check the API connection and sign in again."
          : "";

  return (
    <main className="admin-login">
      <section className="login-aside" aria-label="Platform administration">
        <Link className="brand brand-inverse" href="/admin/login">
          ConferenceBookManager
        </Link>
        <div>
          <p className="eyebrow">Platform administration</p>
          <h1>Conference records, managed with care.</h1>
        </div>
        <p className="login-aside-note">Secure access for authorized administrators.</p>
      </section>
      <section className="login-panel">
        <div className="login-form-wrap">
          <p className="eyebrow">Administrator sign in</p>
          <h2>Welcome back.</h2>
          <p className="muted">Use your Platform Admin account to continue.</p>
          {notice && <div className="notice" role="status">{notice}</div>}
          {error && <div className="form-error" role="alert">{error}</div>}
          <form className="form-stack" onSubmit={submit}>
            <label className="field-label" htmlFor="admin-email">
              Email address
              <input
                autoComplete="username"
                id="admin-email"
                name="email"
                onChange={(event) => setEmail(event.target.value)}
                required
                type="email"
                value={email}
              />
            </label>
            <label className="field-label" htmlFor="admin-password">
              Password
              <input
                autoComplete="current-password"
                id="admin-password"
                name="password"
                onChange={(event) => setPassword(event.target.value)}
                required
                type="password"
                value={password}
              />
            </label>
            <button className="button button-primary button-wide" disabled={submitting} type="submit">
              {submitting ? "Verifying…" : "Sign in"}
            </button>
          </form>
          <p className="login-footnote">
            Access is restricted to Platform Admins.{" "}
            <Link href="/admin/login">Return to sign in</Link>
          </p>
          <p className="login-footnote">
            <Link href="/forgot-password">Forgot your password?</Link>
          </p>
          <p className="login-footnote">
            University member?{" "}
            <Link href="/university/login">Sign in to your university workspace</Link>
          </p>
        </div>
      </section>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<main className="center-state">Loading sign in…</main>}>
      <LoginForm />
    </Suspense>
  );
}
