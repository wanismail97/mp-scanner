import type { ApiClient } from "@mp-scanner/api-client";
import type { UserOut } from "@mp-scanner/shared-types";
import Constants from "expo-constants";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { login as apiLogin, clientFor, normalizeServer, type Session } from "@/services/api";
import { getItem, KEYS, removeItem, setItem } from "@/services/storage";

interface SessionState {
  ready: boolean;
  session: Session | null;
  /** Server shown on the sign-in screen: last used, or the build default. */
  lastServer: string;
  api: ApiClient | null;
  signIn: (server: string, email: string, password: string) => Promise<UserOut>;
  signOut: () => Promise<void>;
  /** Hook for cleanup that must run before the token is dropped (e.g. device unregister). */
  setBeforeSignOut: (fn: (() => Promise<void>) | null) => void;
}

const SessionContext = createContext<SessionState | null>(null);

const defaultServer = String(Constants.expoConfig?.extra?.apiUrl ?? "");

export function SessionProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [session, setSession] = useState<Session | null>(null);
  const [lastServer, setLastServer] = useState(defaultServer);
  const [beforeSignOut, setBeforeSignOutState] = useState<(() => Promise<void>) | null>(null);

  useEffect(() => {
    (async () => {
      const [server, token, expiresAt] = await Promise.all([
        getItem(KEYS.server),
        getItem(KEYS.token),
        getItem(KEYS.tokenExpiresAt),
      ]);
      if (server) setLastServer(server);
      if (server && token && expiresAt && new Date(expiresAt) > new Date()) {
        setSession({ server, token, expiresAt });
      }
      setReady(true);
    })();
  }, []);

  const clear = useCallback(async () => {
    await Promise.all([removeItem(KEYS.token), removeItem(KEYS.tokenExpiresAt)]);
    setSession(null);
  }, []);

  const api = useMemo(
    () => (session ? clientFor(session.server, session.token, () => void clear()) : null),
    [session, clear],
  );

  const signIn = useCallback(async (serverInput: string, email: string, password: string) => {
    const server = normalizeServer(serverInput);
    const result = await apiLogin(server, email.trim().toLowerCase(), password);
    await Promise.all([
      setItem(KEYS.server, server),
      setItem(KEYS.token, result.access_token),
      setItem(KEYS.tokenExpiresAt, result.expires_at),
    ]);
    setLastServer(server);
    setSession({ server, token: result.access_token, expiresAt: result.expires_at });
    return result.user;
  }, []);

  const signOut = useCallback(async () => {
    try {
      await beforeSignOut?.();
    } finally {
      await clear();
    }
  }, [beforeSignOut, clear]);

  const setBeforeSignOut = useCallback((fn: (() => Promise<void>) | null) => {
    setBeforeSignOutState(() => fn);
  }, []);

  const value = useMemo(
    () => ({ ready, session, lastServer, api, signIn, signOut, setBeforeSignOut }),
    [ready, session, lastServer, api, signIn, signOut, setBeforeSignOut],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionState {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used inside SessionProvider");
  return ctx;
}

/** The API client of the signed-in user. Only used under the authenticated layout. */
export function useApi(): ApiClient {
  const { api } = useSession();
  if (!api) throw new Error("Not signed in");
  return api;
}
