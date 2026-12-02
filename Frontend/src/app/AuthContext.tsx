import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import type { SessionUser } from "../lib/auth/authClient";
import {
  clearAccessToken,
  logoutRequest,
  refreshSession,
  setUnauthorizedHandler,
} from "../lib/auth/authClient";

/**
 * Session state: 'booting' while the silent refresh runs, then
 * 'authed' | 'anon'. Route guards wait for the boot to finish so a
 * valid refresh cookie never flashes the login screen.
 */
type AuthStatus = "booting" | "authed" | "anon";

interface AuthState {
  status: AuthStatus;
  user: SessionUser | null;
  login: (user: SessionUser) => void;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

/**
 * The boot probe fires exactly one /api/auth/refresh per truly fresh
 * page load. React StrictMode double-runs mount effects in dev — share
 * the in-flight/restored probe promise within a small window so the
 * second (dev-only) mount reuses it instead of hitting 401 twice.
 */
let bootProbe: { at: number; promise: Promise<SessionUser | null> } | null = null;

function bootProbeOnce(): Promise<SessionUser | null> {
  if (bootProbe && Date.now() - bootProbe.at < 30_000) {
    return bootProbe.promise;
  }
  bootProbe = { at: Date.now(), promise: refreshSession() };
  return bootProbe.promise;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("booting");
  const [user, setUser] = useState<SessionUser | null>(null);

  useEffect(() => {
    // Any 401 that survives apiFetch's refresh-retry means the
    // session is genuinely gone.
    setUnauthorizedHandler(() => {
      setUser(null);
      setStatus("anon");
    });

    let alive = true;
    void bootProbeOnce().then((restored) => {
      if (!alive) return;
      if (restored) {
        setUser(restored);
        setStatus("authed");
      } else {
        setStatus("anon");
      }
    });
    return () => {
      alive = false;
    };
  }, []);

  const login = useCallback((nextUser: SessionUser) => {
    setUser(nextUser);
    setStatus("authed");
  }, []);

  const logout = useCallback(async () => {
    await logoutRequest();
    clearAccessToken();
    setUser(null);
    setStatus("anon");
  }, []);

  return (
    <AuthContext.Provider value={{ status, user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth outside AuthProvider");
  return context;
}
