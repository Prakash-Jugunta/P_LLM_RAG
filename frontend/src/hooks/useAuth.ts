import { useEffect, useState, useSyncExternalStore } from "react";
import { api, errorMessage, onSessionExpired } from "../api/client";
import { getToken, setToken, subscribe } from "../api/session";
import type { LoginRequest, RegisterRequest, User } from "../api/types";

export function useAuth() {
  const token = useSyncExternalStore(subscribe, getToken);
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    onSessionExpired(() => setNotice("Your session has expired. Please sign in again."));
    return () => onSessionExpired(null);
  }, []);

  useEffect(() => {
    let cancelled = false;
    setUser(null);
    setError("");
    if (token) {
      api.me()
        .then((current) => { if (!cancelled) setUser(current); })
        .catch((err: unknown) => { if (!cancelled) setError(errorMessage(err)); });
    }
    return () => { cancelled = true; };
  }, [token, attempt]);

  async function login(body: LoginRequest): Promise<void> {
    const result = await api.login(body);
    setNotice("");
    setToken(result.access_token);
  }

  async function register(body: RegisterRequest): Promise<void> {
    const result = await api.register(body);
    setNotice("");
    setToken(result.access_token);
  }

  function logout(): void {
    // The API has no logout endpoint; discard the JWT stored in this browser tab.
    setNotice("");
    setUser(null);
    setToken("");
  }

  return { token, user, error, notice, login, register, logout, retry: () => setAttempt((n) => n + 1) };
}
