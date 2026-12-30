import { useState, type FormEvent } from "react";
import { errorMessage } from "../api/client";
import type { LoginRequest, RegisterRequest } from "../api/types";

interface Props {
  notice: string;
  onLogin: (body: LoginRequest) => Promise<void>;
  onRegister: (body: RegisterRequest) => Promise<void>;
}

export function AuthPage({ notice, onLogin, onRegister }: Props) {
  const [registering, setRegistering] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [tenant, setTenant] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent): Promise<void> {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (registering) await onRegister({ tenant_name: tenant.trim(), email: email.trim(), password });
      else await onLogin({ email: email.trim(), password });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function switchMode(): void {
    setRegistering(!registering);
    setError("");
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="brand"><span className="brand-mark">D</span><span>Document Intelligence</span></div>
        <h1>{registering ? "Create your account" : "Welcome back"}</h1>
        <p className="muted">Upload your documents and ask questions with answers linked to their sources.</p>
        {notice && <div className="notice info" role="status">{notice}</div>}
        {error && <div className="notice error" role="alert">{error}</div>}
        <form onSubmit={submit} className="stack">
          {registering && (
            <label>
              Workspace name
              <input value={tenant} onChange={(e) => setTenant(e.target.value)} minLength={2} maxLength={120}
                required placeholder="e.g. my-team" autoComplete="organization" />
              <small>Enter a name to create your document workspace.</small>
            </label>
          )}
          <label>
            Email
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
              minLength={5} maxLength={255} required autoComplete="email" placeholder="you@example.com" />
          </label>
          <label>
            Password
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
              minLength={registering ? 8 : undefined} maxLength={registering ? 128 : undefined}
              required autoComplete={registering ? "new-password" : "current-password"} />
            {registering && <small>Use at least 8 characters.</small>}
          </label>
          <button className="primary" disabled={busy}>
            {busy ? "Please wait…" : registering ? "Create account" : "Sign in"}
          </button>
        </form>
        <p className="auth-switch">
          {registering ? "Already have an account?" : "New here?"}{" "}
          <button type="button" className="link" onClick={switchMode} disabled={busy}>
            {registering ? "Sign in" : "Create an account"}
          </button>
        </p>
      </section>
    </main>
  );
}
