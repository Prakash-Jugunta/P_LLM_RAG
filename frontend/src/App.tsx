import { useAuth } from "./hooks/useAuth";
import { AuthPage } from "./pages/AuthPage";
import { WorkspacePage } from "./pages/WorkspacePage";

export default function App() {
  const auth = useAuth();

  if (!auth.token) {
    return <AuthPage notice={auth.notice} onLogin={auth.login} onRegister={auth.register} />;
  }
  if (!auth.user) {
    return (
      <main className="auth-page">
        <section className="auth-card stack">
          {auth.error ? (
            <>
              <div className="notice error" role="alert">{auth.error}</div>
              <button className="primary" onClick={auth.retry}>Retry</button>
            </>
          ) : <p role="status">Loading your session…</p>}
          <button className="secondary" onClick={auth.logout}>Log out</button>
        </section>
      </main>
    );
  }

  // The workspace unmounts on logout, clearing its documents and chat.
  return <WorkspacePage key={auth.user.id} user={auth.user} onLogout={auth.logout} />;
}
